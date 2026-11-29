#!/usr/bin/env python3
"""Score Claude's edit labels against real reverts.

  python ai/score_labels.py --labels ai/labels/labels_<date>.csv --truth <folder with edit_truth JSON from Databricks>

Truth: edit_truth.was_reverted (reverted by someone else; self-reverts excluded), exported by databricks/05_export.py.
Positive class = vandalism (Claude) vs was_reverted (truth). 'unclear' labels are reported separately and scored
both ways (as good faith, and dropped).
Baselines on the SAME edits, so the comparison is fair:
  * temp_account rule: predict reverted if the editor is a temporary account
  * removal rule:      predict reverted if the edit removed >= 200 bytes
  * newcomer rule:     predict reverted if temporary account or editor has < 10 edits
Writes ai/output/score_<labels file stem>.md with every number and how it was computed.
"""
import argparse
import csv
import glob
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_truth(folder):
    t = {}
    for f in glob.glob(os.path.join(folder, "**", "*.json"), recursive=True):
        for line in open(f, encoding="utf-8"):
            if line.strip():
                d = json.loads(line)
                t[d["event_id"]] = d
    return t


def to_bool(v):
    return str(v).strip().lower() in ("true", "1", "yes")


def metrics(pairs):
    tp = sum(p and y for p, y in pairs)
    fp = sum(p and not y for p, y in pairs)
    fn = sum((not p) and y for p, y in pairs)
    tn = sum((not p) and (not y) for p, y in pairs)
    n = len(pairs)
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    acc = (tp + tn) / n if n else None
    return dict(n=n, tp=tp, fp=fp, fn=fn, tn=tn, precision=prec, recall=rec, f1=f1, accuracy=acc)


def fmt(x):
    return "n/a" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))


def auc(scores):
    """ROC AUC from (score, label) pairs, ties counted half (Mann-Whitney)."""
    pos = [s for s, y in scores if y]
    neg = [s for s, y in scores if not y]
    if not pos or not neg:
        return None
    wins = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    return wins / (len(pos) * len(neg))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--truth", required=True)
    a = ap.parse_args()

    truth = load_truth(a.truth)
    rows = list(csv.DictReader(open(a.labels, encoding="utf-8")))
    matched = [r for r in rows if r["event_id"] in truth]
    missing = len(rows) - len(matched)
    leaks = sum(to_bool(r.get("used_leak")) for r in matched)
    clean = [r for r in matched if not to_bool(r.get("used_leak"))]
    y = {r["event_id"]: bool(truth[r["event_id"]]["was_reverted"]) for r in clean}

    counts = {}
    for r in clean:
        counts[r["label"]] = counts.get(r["label"], 0) + 1

    claude_all = [(r["label"] == "vandalism", y[r["event_id"]]) for r in clean]
    claude_sure = [(r["label"] == "vandalism", y[r["event_id"]]) for r in clean if r["label"] != "unclear"]

    def num(v, default=0.0):
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    base = {
        "temporary account": [(to_bool(r["editor_is_anon"]), y[r["event_id"]]) for r in clean],
        "removed >= 200 bytes": [(num(r["byte_delta"]) <= -200, y[r["event_id"]]) for r in clean],
        "temporary or < 10 edits": [(to_bool(r["editor_is_anon"]) or num(r["editor_edit_count"], 1e9) < 10,
                                     y[r["event_id"]]) for r in clean],
    }
    auc_claude = auc([(num(r["p_vandalism"]), y[r["event_id"]]) for r in clean])
    reverted = sum(y.values())

    lines = [f"# Claude vs real reverts: {Path(a.labels).name}", "",
             f"Produced by `python ai/score_labels.py --labels {a.labels} --truth <edit_truth export>`.", "",
             "| item | value |", "|---|---|",
             f"| labeled rows | {len(rows)} |",
             f"| rows without truth (not in export) | {missing} |",
             f"| rows dropped for leak | {leaks} |",
             f"| scored rows | {len(clean)} |",
             f"| truly reverted (by someone else) | {reverted} ({100 * reverted / max(len(clean), 1):.1f}%) |",
             f"| diffs used | {sum(to_bool(r.get('used_diff')) for r in clean)} |"]
    lines += ["", "| Claude label | edits |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(counts.items())]
    lines += ["", "| predictor | n | TP | FP | FN | TN | precision | recall | F1 | accuracy |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for name, pairs in [("Claude (unclear = good faith)", claude_all), ("Claude (unclear dropped)", claude_sure)] + \
            [(f"baseline: {k}", v) for k, v in base.items()]:
        m = metrics(pairs)
        lines.append(f"| {name} | {m['n']} | {m['tp']} | {m['fp']} | {m['fn']} | {m['tn']} | {fmt(m['precision'])} | "
                     f"{fmt(m['recall'])} | {fmt(m['f1'])} | {fmt(m['accuracy'])} |")
    lines += ["", f"ROC AUC of Claude's p_vandalism vs was_reverted: {fmt(auc_claude)}", "",
              "Caveat: was_reverted is a proxy. Some reverted edits are good-faith (policy, sourcing) and some vandalism "
              "is never reverted inside the collected window, so neither precision nor recall can reach 1 even for a "
              "perfect labeler. The baselines face the same proxy."]

    out = ROOT / "ai" / "output" / f"score_{Path(a.labels).stem}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print("\nwrote", out)


if __name__ == "__main__":
    main()
