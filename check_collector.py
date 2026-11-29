#!/usr/bin/env python3
"""Check what collector.py has landed under %WIKIWATCH_DIR%\\raw.

Reports files, events, earliest/latest meta.dt, events per event-hour (empty hours flagged),
malformed lines, disk use, bytes per million events and the resume-by date.

Default check per line: starts with '{', ends with '}' and has a meta.dt. Use --full to json.loads every line (slower).
"""
import argparse
import gzip
import json
import os
import re
import sys
import zlib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(os.environ.get("WIKIWATCH_DIR", r"C:\wikiwatch-data"))
DATA_DIR = BASE_DIR
RAW_DIR = DATA_DIR / "raw"
INPROGRESS_DIR = DATA_DIR / "_inprogress"
DT_RE = re.compile(rb'"dt"\s*:\s*"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z)"')
TOPIC_RE = re.compile(rb'"topic"\s*:\s*"([^"]+)"')
RETENTION_DAYS = 7
SAFETY_DAYS = 1


def scan_file(args):
    path, full = args
    n = malformed = 0
    hours = Counter()
    mn = mx = None
    topics = {}  # topic -> [events, min_dt, max_dt]
    error = None
    try:
        with gzip.open(path, "rb") as fh:
            for line in fh:
                n += 1
                s = line.rstrip()
                m = DT_RE.search(s, 0, 2000)
                ok = bool(m) and s.startswith(b"{") and s.endswith(b"}")
                if ok and full:
                    try:
                        json.loads(s)
                    except ValueError:
                        ok = False
                if not ok:
                    malformed += 1
                    continue
                dt = m.group(1).decode()
                hours[dt[:13]] += 1
                if mn is None or dt < mn:
                    mn = dt
                if mx is None or dt > mx:
                    mx = dt
                tm = TOPIC_RE.search(s, 0, 2000)
                t = tm.group(1).decode() if tm else "?"
                st = topics.setdefault(t, [0, dt, dt])
                st[0] += 1
                st[1] = min(st[1], dt)
                st[2] = max(st[2], dt)
    except (EOFError, OSError, zlib.error) as e:
        error = f"{type(e).__name__}: {e}"
    return str(path), n, malformed, mn, mx, hours, topics, error


def parse_dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", action="store_true", help="parse every line as JSON")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--stream", choices=["recentchange", "page_change"], default="recentchange",
                    help="which collector's files to check (same layout as collector.py --stream)")
    args = ap.parse_args()
    global DATA_DIR, RAW_DIR, INPROGRESS_DIR
    if args.stream != "recentchange":
        DATA_DIR = BASE_DIR / args.stream
        RAW_DIR = DATA_DIR / "raw"
        INPROGRESS_DIR = DATA_DIR / "_inprogress"

    files = sorted(RAW_DIR.rglob("*.jsonl.gz"))
    print(f"Data dir: {DATA_DIR}")
    if not files:
        print("No files under raw\\ yet.")
        return 1

    total = malformed = 0
    hours = Counter()
    mn = mx = None
    topics = {}
    bad_files = []
    disk = sum(f.stat().st_size for f in files)

    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, (path, n, mal, fmin, fmax, fh, ft, err) in enumerate(
            ex.map(scan_file, [(f, args.full) for f in files]), 1
        ):
            for t, (tn, tmin, tmax) in ft.items():
                st = topics.setdefault(t, [0, tmin, tmax])
                st[0] += tn
                st[1] = min(st[1], tmin)
                st[2] = max(st[2], tmax)
            total += n
            malformed += mal
            hours.update(fh)
            if fmin and (mn is None or fmin < mn):
                mn = fmin
            if fmax and (mx is None or fmax > mx):
                mx = fmax
            if err:
                bad_files.append((path, err))
            if i % 10 == 0 or i == len(files):
                print(f"  scanned {i}/{len(files)} files, {total:,} lines", end="\r", flush=True)
    print()

    good = total - malformed
    print("\n== Summary ==")
    print(f"files                 : {len(files):,}")
    print(f"lines                 : {total:,}")
    print(f"valid events          : {good:,}")
    print(f"malformed lines       : {malformed:,}")
    print(f"unreadable/truncated  : {len(bad_files)} file(s)")
    for p, e in bad_files:
        print(f"   {p}: {e}")
    leftovers = list(INPROGRESS_DIR.glob("*.part")) if INPROGRESS_DIR.exists() else []
    print(f"leftover .part files  : {len(leftovers)} (collector recovers these on its next start)")
    print(f"disk (raw)            : {disk / 1e9:.3f} GB ({disk:,} bytes)")
    if good:
        print(f"bytes per million evts: {disk / (good / 1e6):,.0f}")
    if not mn:
        print("No valid events.")
        return 1
    print(f"earliest meta.dt      : {mn}")
    print(f"latest meta.dt        : {mx}")
    span = parse_dt(mx) - parse_dt(mn)
    print(f"history covered       : {span} ({span.total_seconds() / 86400:.2f} days)")
    age = datetime.now(timezone.utc) - parse_dt(mn)
    print(f"earliest event age    : {age.total_seconds() / 86400:.2f} days before now")

    # The stream merges one topic per datacenter; the overall range above can hide a topic that is far behind.
    print("\n== Coverage per topic (the real history covered is the SHORTEST of the busy topics) ==")
    for t, (tn, tmin, tmax) in sorted(topics.items(), key=lambda kv: -kv[1][0]):
        days = (parse_dt(tmax) - parse_dt(tmin)).total_seconds() / 86400
        print(f"{t:<34} events={tn:>12,} ({100 * tn / max(good, 1):5.1f}%)  {tmin} .. {tmax}  ({days:.2f} days)")
    lag = min(tmax for tn, tmin, tmax in topics.values() if tn >= 0.01 * good)
    # The collector stops by design at the moment its run STARTED, so compare with that, not with now.
    target = None
    runs_file = DATA_DIR / "_runs.jsonl"
    if runs_file.exists():
        for line in runs_file.read_text(encoding="utf-8").splitlines():
            try:
                target = json.loads(line).get("start_utc") or target
            except json.JSONDecodeError:
                pass
    if target:
        behind_min = (parse_dt(target) - parse_dt(lag)).total_seconds() / 60
        if behind_min > 5:
            print(f"WARNING: a topic with >=1% of events stops at {lag}, {behind_min:.0f} min before the last run's "
                  f"catch-up target ({target}). Collection is incomplete: run  python collector.py --stream {args.stream} --resume")
        else:
            print(f"OK: every busy topic reached the last run's catch-up target ({target}).")

    # events per event-hour (by meta.dt, not by file)
    # Table ends where the busy topics end; the quiet topic's trickle after that is not a real hour of data.
    first_h = datetime.strptime(mn[:13], "%Y-%m-%dT%H")
    last_h = datetime.strptime(lag[:13], "%Y-%m-%dT%H")
    after = sum(c for h, c in hours.items() if h > lag[:13])
    all_hours = []
    h = first_h
    while h <= last_h:
        all_hours.append(h.strftime("%Y-%m-%dT%H"))
        h += timedelta(hours=1)
    empty = [h for h in all_hours if hours.get(h, 0) == 0]
    counts = sorted(hours.get(h, 0) for h in all_hours[1:-1]) or [0]
    median = counts[len(counts) // 2]
    print(f"\n== Events per event-hour (UTC); first and last hour are partial; median full hour = {median:,} ==")
    for h in all_hours:
        c = hours.get(h, 0)
        flag = ""
        if c == 0:
            flag = "  <-- EMPTY"
        elif median and c < 0.25 * median and h not in (all_hours[0], all_hours[-1]):
            flag = "  <-- LOW (<25% of median)"
        print(f"{h}:00  {c:>10,}{flag}")
    print(f"\nempty hours: {len(empty)}" + (f" -> {', '.join(empty)}" if empty else ""))
    if after:
        print(f"({after:,} events from the quiet topic fall after the busy topics' end and are not in the table)")

    resume_by = parse_dt(lag) + timedelta(days=RETENTION_DAYS - SAFETY_DAYS)
    print("\n== Resume ==")
    print(f"resume-by (slowest busy topic's last meta.dt + {RETENTION_DAYS}d - {SAFETY_DAYS}d): {resume_by:%Y-%m-%d %H:%M} UTC "
          f"= {resume_by.astimezone():%a %Y-%m-%d %H:%M %Z} local")
    print(f"run:  python collector.py --stream {args.stream} --resume   (before that time)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
