#!/usr/bin/env python3
"""WikiWatch collector: Wikimedia EventStreams -> rotated gzip JSONL.

Streams (--stream, default recentchange):
  recentchange   every edit/log/categorize event; files and state at the top of %WIKIWATCH_DIR%
  page_change    mediawiki.page_change.v1: edits with page_id and a language-neutral revision.revert block
                 (undo / rollback / manual + the reverted revision ids); files and state in %WIKIWATCH_DIR%/page_change

Modes (exactly one required):
  --since 7d | 12h | 90m | <ISO timestamp>   first run (relative values get a 30 minute safety margin)
  --resume                                    continue from _last_event_id.txt

Both modes stop by themselves once meta.dt reaches the moment the run started.
Data goes to %WIKIWATCH_DIR% (default C:\\wikiwatch-data), never into the project folder.
"""
import argparse
import ctypes
import gzip
import json
import logging
import os
import re
import signal
import sys
import time
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:  # use the OS certificate store (Windows) so TLS-inspecting proxies/antivirus don't break verification
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

import requests

STREAMS = {
    "recentchange": "https://stream.wikimedia.org/v2/stream/recentchange",
    "page_change": "https://stream.wikimedia.org/v2/stream/mediawiki.page_change.v1",
}
URL = STREAMS["recentchange"]
USER_AGENT = "WikiWatch ADSP32030 student project (CNET mwaseem, UChicago)"
ROTATE_EVENTS = 200_000
ROTATE_SECONDS = 300
SAVE_EVERY = 1000
MAX_BACKOFF = 60
IDLE_EVENTS = 500_000  # a topic silent for this many events from other topics has nothing left to replay
IDLE_SECONDS = 600     # ...or silent this long while connected
SAFETY_MARGIN = timedelta(minutes=30)
ISO_FMT = "%Y-%m-%dT%H:%M:%SZ"

BASE_DIR = Path(os.environ.get("WIKIWATCH_DIR", r"C:\wikiwatch-data"))


def stream_dir(stream):
    """recentchange keeps the original layout (top of WIKIWATCH_DIR); other streams get a subfolder."""
    return BASE_DIR if stream == "recentchange" else BASE_DIR / stream


def set_stream(stream):
    global URL, DATA_DIR, RAW_DIR, INPROGRESS_DIR, LAST_ID_FILE, LAST_DT_FILE, RUNS_FILE, LOG_FILE
    URL = STREAMS[stream]
    DATA_DIR = stream_dir(stream)
    RAW_DIR = DATA_DIR / "raw"
    INPROGRESS_DIR = DATA_DIR / "_inprogress"
    LAST_ID_FILE = DATA_DIR / "_last_event_id.txt"
    LAST_DT_FILE = DATA_DIR / "_last_event_dt.txt"
    RUNS_FILE = DATA_DIR / "_runs.jsonl"
    LOG_FILE = DATA_DIR / "collector.log"


set_stream("recentchange")

log = logging.getLogger("collector")
STOP = {"requested": False}


# ---------------------------------------------------------------- helpers
def utcnow():
    return datetime.now(timezone.utc)


def parse_dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def fmt_td(seconds):
    seconds = int(max(0, seconds))
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    return (f"{d}d " if d else "") + f"{h:02d}:{m:02d}:{s:02d}"


def parse_since(arg, now):
    m = re.fullmatch(r"(\d+)([dhm])", arg.strip().lower())
    if m:
        n, unit = int(m.group(1)), m.group(2)
        delta = {"d": timedelta(days=n), "h": timedelta(hours=n), "m": timedelta(minutes=n)}[unit]
        if delta <= SAFETY_MARGIN:
            sys.exit(f"--since {arg} is not larger than the {SAFETY_MARGIN} safety margin")
        return now - delta + SAFETY_MARGIN
    try:
        dt = parse_dt(arg)
    except ValueError:
        sys.exit(f"--since: cannot parse {arg!r} (use 7d, 12h, 90m or an ISO timestamp)")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def setup_logging():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
    log.setLevel(logging.INFO)
    for h in (logging.StreamHandler(sys.stdout), logging.FileHandler(LOG_FILE, encoding="utf-8")):
        h.setFormatter(fmt)
        log.addHandler(h)


def keep_awake(on):
    """Stop Windows sleeping while we run (must be called from the same thread both times)."""
    if os.name != "nt":
        return
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    try:
        flags = ES_CONTINUOUS | ES_SYSTEM_REQUIRED if on else ES_CONTINUOUS
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception as e:  # noqa: BLE001
        log.warning("SetThreadExecutionState failed: %s", e)


def install_signal_handlers():
    def handler(signum, frame):
        if STOP["requested"]:
            raise KeyboardInterrupt  # second Ctrl+C: stop waiting
        STOP["requested"] = True
        print("\nStop requested, finishing current file...", flush=True)

    signal.signal(signal.SIGINT, handler)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, handler)


def atomic_write(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------- state
def read_last_id():
    if LAST_ID_FILE.exists():
        v = LAST_ID_FILE.read_text(encoding="utf-8").strip()
        return v or None
    return None


def read_previous_last_dt():
    """Last meta.dt per topic saved by the previous run (for the gap warning). Returns {topic: dt}.
    Key "*" = older single-value format (applies to every topic)."""
    if LAST_DT_FILE.exists():
        v = LAST_DT_FILE.read_text(encoding="utf-8").strip()
        if v.startswith("{"):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                pass
        elif v:
            return {"*": v}
    if RUNS_FILE.exists():
        last = None
        for line in RUNS_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    r = json.loads(line)
                    last = r.get("topic_last_dt") or ({"*": r["last_dt"]} if r.get("last_dt") else last)
                except json.JSONDecodeError:
                    pass
        return last or {}
    return {}


def save_state(event_id, topic_dts):
    if event_id:
        atomic_write(LAST_ID_FILE, event_id)
    if topic_dts:
        atomic_write(LAST_DT_FILE, json.dumps(topic_dts, sort_keys=True))


class TopicProgress:
    """Catch-up tracking per Kafka topic.

    recentchange merges one topic per datacenter (eqiad.*, codfw.*). Usually one carries almost all
    traffic and the other is nearly idle; on replay the idle one reaches "now" within seconds. So the run
    is caught up only when EVERY topic has reached the run start, or has nothing left to give (silent for
    IDLE_EVENTS events from the other topics, or IDLE_SECONDS while connected).
    """

    def __init__(self, start_iso):
        self.start_iso = start_iso
        self.max_dt = {}
        self.last_event_no = {}
        self.last_wall = {}
        self.known = set()
        self.n = 0
        self.connected_at = time.monotonic()

    def connected(self):
        self.connected_at = time.monotonic()

    def learn(self, event_id):
        """The SSE id is a JSON list with one entry per subscribed topic: tells us every topic, seen or not."""
        if not event_id:
            return
        try:
            for p in json.loads(event_id):
                self.known.add(p["topic"])
        except (ValueError, TypeError, KeyError):
            pass

    def see(self, topic, dt):
        self.n += 1
        self.known.add(topic)
        if topic not in self.max_dt or dt > self.max_dt[topic]:
            self.max_dt[topic] = dt
        self.last_event_no[topic] = self.n
        self.last_wall[topic] = time.monotonic()

    def done(self, topic):
        if self.max_dt.get(topic, "") >= self.start_iso:
            return True
        quiet_events = self.n - self.last_event_no.get(topic, 0)
        quiet_secs = time.monotonic() - max(self.last_wall.get(topic, 0.0), self.connected_at)
        return quiet_events >= IDLE_EVENTS or quiet_secs >= IDLE_SECONDS

    def caught_up(self):
        return bool(self.max_dt) and all(self.done(t) for t in self.known)

    def behind_dt(self):
        """Slowest topic still replaying (what limits catch-up), or None."""
        pending = [self.max_dt[t] for t in self.known if t in self.max_dt and not self.done(t)]
        return min(pending) if pending else None


# ---------------------------------------------------------------- file writer
class RotatingWriter:
    def __init__(self):
        self.fh = None
        self.part = None
        self.opened_wall = 0.0
        self.opened_utc = None
        self.count = 0
        self.min_dt = None
        self.max_dt = None
        self.files = 0

    def _open(self):
        INPROGRESS_DIR.mkdir(parents=True, exist_ok=True)
        self.opened_utc = utcnow()
        name = f"events-{self.opened_utc:%Y%m%dT%H%M%S}Z.jsonl.gz"
        self.part = INPROGRESS_DIR / (name + ".part")
        n = 1
        while self.part.exists():
            self.part = INPROGRESS_DIR / (name.replace(".jsonl.gz", f"-{n}.jsonl.gz") + ".part")
            n += 1
        self.fh = gzip.open(self.part, "wb", compresslevel=5)
        self.opened_wall = time.monotonic()
        self.count = 0
        self.min_dt = self.max_dt = None

    def write(self, line, dt):
        if self.fh is None:
            self._open()
        self.fh.write(line)
        self.count += 1
        if self.min_dt is None or dt < self.min_dt:
            self.min_dt = dt
        if self.max_dt is None or dt > self.max_dt:
            self.max_dt = dt

    def sync(self):
        """Flush compressed bytes to disk so a crash keeps everything up to the saved id."""
        if self.fh is not None:
            self.fh.flush()

    def should_rotate(self):
        return self.fh is not None and (
            self.count >= ROTATE_EVENTS or time.monotonic() - self.opened_wall >= ROTATE_SECONDS
        )

    def commit(self):
        """Close the current file and move it into raw/ (the only place Auto Loader looks)."""
        if self.fh is None:
            return None
        self.fh.close()
        self.fh = None
        if self.count == 0:
            self.part.unlink(missing_ok=True)
            return None
        folder = RAW_DIR / f"ingest_date={self.opened_utc:%Y-%m-%d}" / f"ingest_hour={self.opened_utc:%H}"
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / self.part.name[: -len(".part")]
        n = 1
        while dest.exists():
            dest = folder / self.part.name[: -len(".part")].replace(".jsonl.gz", f"-{n}.jsonl.gz")
            n += 1
        os.replace(self.part, dest)
        self.files += 1
        info = (dest, self.count, self.min_dt, self.max_dt)
        return info


def recover_orphans():
    """Salvage .part files left behind by a crash: keep complete, valid lines, move into raw/."""
    if not INPROGRESS_DIR.exists():
        return
    for part in sorted(INPROGRESS_DIR.glob("*.part")):
        lines = []
        try:
            with gzip.open(part, "rb") as f:
                for line in f:
                    if line.endswith(b"\n"):
                        try:
                            json.loads(line)
                        except ValueError:
                            continue
                        lines.append(line)
        except (EOFError, OSError, zlib.error):
            pass  # truncated tail is expected after a crash
        if lines:
            now = utcnow()
            folder = RAW_DIR / f"ingest_date={now:%Y-%m-%d}" / f"ingest_hour={now:%H}"
            folder.mkdir(parents=True, exist_ok=True)
            dest = folder / (part.name[: -len(".part")].replace(".jsonl.gz", "-recovered.jsonl.gz"))
            tmp = INPROGRESS_DIR / (dest.name + ".part")
            with gzip.open(tmp, "wb", compresslevel=5) as out:
                out.writelines(lines)
            os.replace(tmp, dest)
            log.warning("recovered %d events from orphan %s -> %s", len(lines), part.name, dest.name)
        else:
            log.warning("orphan %s had no complete events, discarded", part.name)
        part.unlink(missing_ok=True)


# ---------------------------------------------------------------- SSE
def sse_events(resp):
    """Yield (event_id, data) per SSE block. Ignores event:, retry: and comments."""
    data_lines = []
    event_id = None
    for raw in resp.iter_lines(chunk_size=None):
        line = raw.decode("utf-8", errors="replace")
        if line == "":
            if data_lines:
                yield event_id, "\n".join(data_lines)
            data_lines = []
            continue
        if line.startswith(":"):
            continue
        field, _, value = line.partition(":")
        if value.startswith(" "):
            value = value[1:]
        if field == "data":
            data_lines.append(value)
        elif field == "id":
            event_id = value
        # event / retry / unknown fields ignored on purpose


class FatalHTTP(Exception):
    pass


# ---------------------------------------------------------------- main run
def run(args):
    start = utcnow().replace(microsecond=0)
    start_iso = start.strftime(ISO_FMT)  # lexical compare with meta.dt works (same fixed format)
    mode = "resume" if args.resume else "since"

    last_id = None
    since_iso = None
    prev_last_dt = {}
    if args.resume:
        last_id = read_last_id()
        if not last_id:
            sys.exit(f"--resume needs {LAST_ID_FILE}, which does not exist. "
                     f"Run with --stream {args.stream} --since 7d first.")
        prev_last_dt = read_previous_last_dt()
        log.info("RESUME from saved id %s; previous run's last meta.dt per topic: %s", last_id, prev_last_dt)
    else:
        since = parse_since(args.since, start)
        since_iso = since.strftime(ISO_FMT)
        if LAST_ID_FILE.exists():
            log.warning("%s already exists: this --since run will re-download data (dedupe on event_id in EDA)",
                        LAST_ID_FILE.name)
        log.info("SINCE %s (asked for %s)", since_iso, args.since)
    log.info("stream %s (%s)", args.stream, URL)
    log.info("run started %s; will stop when every topic's meta.dt >= %s (or the topic has gone idle); data dir %s",
             start_iso, start_iso, DATA_DIR)

    recover_orphans()

    writer = RotatingWriter()
    stats = {
        "events": 0, "canary": 0, "malformed": 0, "reconnects": 0,
        "first_dt": None, "last_dt": None, "reason": None,
    }
    cur_id = last_id
    t0 = time.monotonic()
    deadline = t0 + args.max_minutes * 60 if args.max_minutes else None
    topics = TopicProgress(start_iso)
    topics.learn(last_id)
    gap_checked = set()
    behind_at_start = {}  # first behind_dt seen, for the ETA
    since_save = 0
    backoff = 1
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "text/event-stream"})

    def log_file(info):
        path, n, mn, mx = info
        elapsed = max(time.monotonic() - t0, 1e-9)
        behind = topics.behind_dt()  # slowest topic still replaying
        remaining = (start - parse_dt(behind)).total_seconds() if behind else 0
        eta = "n/a"
        if behind and "dt" in behind_at_start:
            speed = (parse_dt(behind) - parse_dt(behind_at_start["dt"])).total_seconds() / elapsed
            if speed > 0:
                eta = fmt_td(remaining / speed)
        log.info("FILE %s events=%d dt=[%s .. %s] total=%d replaying_at=%s behind_now=%s eta=%s rate=%.0f ev/s",
                 path.name, n, mn, mx, stats["events"], behind or "caught up", fmt_td(remaining), eta,
                 stats["events"] / elapsed)

    def commit_and_save():
        info = writer.commit()
        save_state(cur_id, topics.max_dt)
        if info:
            log_file(info)

    try:
        while not STOP["requested"] and stats["reason"] is None:
            headers = {}
            params = {}
            if cur_id:
                headers["Last-Event-ID"] = cur_id
            elif since_iso:
                params["since"] = since_iso
            try:
                with session.get(URL, headers=headers, params=params, stream=True, timeout=(15, 90)) as resp:
                    if resp.status_code != 200:
                        body = resp.text[:200].replace("\n", " ")
                        if resp.status_code == 429 or resp.status_code >= 500:
                            raise requests.RequestException(f"HTTP {resp.status_code}: {body}")
                        raise FatalHTTP(f"HTTP {resp.status_code}: {body}")
                    log.info("connected (since=%s, last_id=%s)", params.get("since"), "yes" if cur_id else "no")
                    topics.connected()
                    for event_id, data in sse_events(resp):
                        backoff = 1
                        try:
                            ev = json.loads(data)
                            meta = ev["meta"]
                            dt = meta["dt"]
                            if not isinstance(dt, str):
                                raise TypeError("meta.dt is not a string")
                        except (ValueError, KeyError, TypeError):
                            stats["malformed"] += 1
                            continue
                        if event_id:
                            cur_id = event_id
                            topics.learn(event_id)
                        if meta.get("domain") == "canary":
                            stats["canary"] += 1
                            continue

                        topic = meta.get("topic") or "?"
                        if stats["first_dt"] is None:
                            stats["first_dt"] = dt
                        if args.resume and topic not in gap_checked:
                            gap_checked.add(topic)
                            prev = prev_last_dt.get(topic) or prev_last_dt.get("*")
                            if not prev:
                                log.warning("no previous last-dt recorded for %s, cannot check for a gap", topic)
                            else:
                                gap = (parse_dt(dt) - parse_dt(prev)).total_seconds()
                                expired_before = start - timedelta(days=7)
                                if gap > 120 and parse_dt(prev) > expired_before:
                                    # The saved position is still inside the ~7-day retention window, so the
                                    # server resumed exactly there: nothing expired, the topic was just quiet.
                                    log.info("continuity OK on %s: no events for %s (%s .. %s); the saved position "
                                             "is inside the 7-day retention window, so the topic was quiet, "
                                             "nothing expired", topic, fmt_td(gap), prev, dt)
                                elif gap > 120:
                                    log.warning("WARNING: GAP of %s (%d s) on %s between previous run (%s) and first "
                                                "new event (%s). History expired in between; that data is lost.",
                                                fmt_td(gap), gap, topic, prev, dt)
                                else:
                                    log.info("continuity OK on %s: first new event %s, previous run's last %s",
                                             topic, dt, prev)

                        if "\n" in data or not data.endswith("}"):
                            ev["_ingested_at"] = round(time.time(), 3)
                            line = (json.dumps(ev, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
                        else:
                            line = (data[:-1] + f',"_ingested_at":{time.time():.3f}}}\n').encode("utf-8")
                        writer.write(line, dt)
                        topics.see(topic, dt)
                        stats["events"] += 1
                        stats["last_dt"] = dt if stats["last_dt"] is None or dt > stats["last_dt"] else stats["last_dt"]
                        since_save += 1

                        if since_save >= SAVE_EVERY:
                            writer.sync()
                            save_state(cur_id, topics.max_dt)
                            since_save = 0
                            if "dt" not in behind_at_start and topics.behind_dt():
                                behind_at_start["dt"] = topics.behind_dt()
                        if writer.should_rotate():
                            commit_and_save()
                            since_save = 0
                        if dt >= start_iso and topics.caught_up():
                            stats["reason"] = "caught_up"
                            break
                        if deadline and time.monotonic() >= deadline:
                            stats["reason"] = "time_limit"
                            break
                        if STOP["requested"]:
                            break
                    else:
                        log.info("stream closed by server, reconnecting")
                        stats["reconnects"] += 1
                        time.sleep(1)
            except FatalHTTP as e:
                log.error("fatal: %s", e)
                stats["reason"] = "fatal_http"
            except (requests.RequestException, OSError) as e:
                stats["reconnects"] += 1
                log.warning("connection problem (%s: %s); retry in %d s", type(e).__name__, e, backoff)
                end = time.monotonic() + backoff
                while time.monotonic() < end and not STOP["requested"]:
                    time.sleep(0.25)
                backoff = min(MAX_BACKOFF, backoff * 2)
        if stats["reason"] is None:
            stats["reason"] = "interrupted"
    except KeyboardInterrupt:
        stats["reason"] = "interrupted"
    finally:
        try:
            commit_and_save()
        finally:
            summary = {
                "mode": mode,
                "args": sys.argv[1:],
                "start_utc": start_iso,
                "end_utc": utcnow().strftime(ISO_FMT),
                "first_dt": stats["first_dt"],
                "last_dt": stats["last_dt"],
                "topic_last_dt": topics.max_dt,
                "events": stats["events"],
                "canary_dropped": stats["canary"],
                "malformed_dropped": stats["malformed"],
                "files": writer.files,
                "reconnects": stats["reconnects"],
                "reason": stats["reason"],
            }
            with open(RUNS_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(summary) + "\n")
            log.info("RUN END reason=%s events=%d files=%d canary_dropped=%d malformed_dropped=%d dt=[%s .. %s]",
                     stats["reason"], stats["events"], writer.files, stats["canary"], stats["malformed"],
                     stats["first_dt"], stats["last_dt"])
    return 0 if stats["reason"] in ("caught_up", "interrupted", "time_limit") else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--since", help="7d, 12h, 90m or an ISO timestamp; start of the first run")
    g.add_argument("--resume", action="store_true", help="continue from _last_event_id.txt")
    ap.add_argument("--stream", choices=sorted(STREAMS), default="recentchange",
                    help="which EventStreams feed to collect (default recentchange)")
    ap.add_argument("--max-minutes", type=float, default=None,
                    help="stop cleanly after this many minutes even if not caught up (for scheduled cloud runs)")
    args = ap.parse_args()
    set_stream(args.stream)

    setup_logging()
    install_signal_handlers()
    keep_awake(True)
    try:
        return run(args)
    finally:
        keep_awake(False)


if __name__ == "__main__":
    sys.exit(main())
