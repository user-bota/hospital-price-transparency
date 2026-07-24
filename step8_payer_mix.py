#!/usr/bin/env python3
"""
Whole-file payer mix: what fraction of a hospital's TOTAL payer-lines
(not just the allowed-amount-populated subset) are Medicaid managed care,
Medicare Advantage, or ACA Exchange, vs mainstream commercial.

This is the upgrade from ownership-bucket comparison to a continuous
predictor: if allowed-amount coverage scales with public-program payer
exposure, plotting coverage against this share should show a roughly
monotonic relationship, explaining hospitals like UT Southwestern and
Methodist Dallas that don't fit cleanly into an ownership-type bucket.

Usage:
    python step8_payer_mix.py data/raw/X.csv --skiprows 2
    python step8_payer_mix.py data/raw/X.json --array-key standard_charge_information

Appends one row per file to data/extract/payer_mix_report.csv.
"""
import os
import sys
import argparse
from collections import defaultdict

import ijson

from mrf_io import detect_csv_encoding, open_json_binary


CHUNK_ROWS = 200_000
REPORT_PATH = os.path.join("data", "extract", "payer_mix_report.csv")
BUCKETS = ["medicaid", "medicare_advantage", "aca_exchange", "commercial", "other"]


def classify_plan(payer, plan):
    text = f"{payer or ''} {plan or ''}".lower()
    if any(k in text for k in ["star plus", "star medicaid", " star ", "starplus", "chip",
                                "medicaid"]):
        return "medicaid"
    if "medicare advantage" in text or "medicare" in text or "mcr" in text:
        return "medicare_advantage"
    if "exchange" in text or " aca " in text or text.strip().endswith("aca"):
        return "aca_exchange"
    if any(k in text for k in ["ppo", "hmo", "commercial", "pos", "epo", "indemnity",
                                "umr", "whole health", "managed care"]):
        return "commercial"
    return "other"


def mix_csv(path, skiprows):
    import pandas as pd

    counts = defaultdict(int)
    total = 0

    reader = pd.read_csv(path, skiprows=skiprows, dtype=str, chunksize=CHUNK_ROWS,
                          keep_default_na=False, encoding=detect_csv_encoding(path))
    for chunk in reader:
        if "payer_name" not in chunk.columns:
            continue
        total += len(chunk)
        plan_col = chunk["plan_name"] if "plan_name" in chunk.columns else pd.Series([""] * len(chunk))
        buckets = chunk["payer_name"].combine(plan_col, classify_plan)
        for b, n in buckets.value_counts().items():
            counts[b] += int(n)

    return total, counts


def mix_json(path, array_key):
    counts = defaultdict(int)
    total = 0

    with open_json_binary(path) as f:
        items = ijson.items(f, f"{array_key}.item")
        for item in items:
            for charge in item.get("standard_charges", []):
                for payer in charge.get("payers_information", []):
                    total += 1
                    b = classify_plan(payer.get("payer_name", ""), payer.get("plan_name", ""))
                    counts[b] += 1

    return total, counts


def append_report(filename, total, counts):
    import csv
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    is_new = not os.path.exists(REPORT_PATH)
    with open(REPORT_PATH, "a", newline="") as f:
        w = csv.writer(f)
        if is_new:
            header = ["file", "total_entries"]
            for b in BUCKETS:
                header += [f"{b}_count", f"{b}_pct"]
            header.append("public_program_pct")
            w.writerow(header)
        row = [filename, total]
        public_pct = 0
        for b in BUCKETS:
            n = counts.get(b, 0)
            pct = round(100 * n / total, 4) if total else 0
            row += [n, pct]
            if b in ("medicaid", "medicare_advantage", "aca_exchange"):
                public_pct += pct
        row.append(round(public_pct, 4))
        w.writerow(row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--skiprows", type=int, default=None)
    ap.add_argument("--array-key", type=str, default=None)
    args = ap.parse_args()

    if args.path.lower().endswith(".json"):
        if args.array_key is None:
            sys.exit("JSON input requires --array-key")
        total, counts = mix_json(args.path, args.array_key)
    else:
        if args.skiprows is None:
            sys.exit("CSV input requires --skiprows")
        total, counts = mix_csv(args.path, args.skiprows)

    print(f"total entries: {total:,}")
    public_pct = 0
    for b in BUCKETS:
        n = counts.get(b, 0)
        pct = 100 * n / total if total else 0
        print(f"  {b:20s}: {n:>10,}  ({pct:.3f}%)")
        if b in ("medicaid", "medicare_advantage", "aca_exchange"):
            public_pct += pct
    print(f"\npublic-program share (medicaid+MA+ACA): {public_pct:.3f}%")

    append_report(os.path.basename(args.path), total, counts)


if __name__ == "__main__":
    main()
