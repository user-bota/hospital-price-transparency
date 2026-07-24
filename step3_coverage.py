#!/usr/bin/env python3
"""
File-wide knowability check: what fraction of a hospital's ENTIRE payer-line
list carries actual-paid data (median_amount / percentiles / count), vs just
a negotiated dollar or percentage rate.

This is the headline metric for the knowability question - it scans every
row/entry in the raw file, not just the target-code comparison subset.
Streams the source so a multi-GB file is never held in memory.

Reported separately for device codes vs procedure codes. This split exists
because HCPCS device/implant codes (C-codes, L-codes, V-codes, E-codes -
anchors, screws, IOLs, prosthetics) get reimbursed on a percent-of-billed-
charges basis far more often than CPT/MS-DRG procedure codes do, since a
device's cost varies by manufacturer/model in a way a flat negotiated rate
can't capture. That means device-code volume inflates a blended coverage
number in a way that has nothing to do with how much a hospital reports on
the actual services (imaging, labs, surgery, DRGs) the project cares about.
Blending them back into one number after this was known would silently
reintroduce the same distortion.

Usage:
    python step3_coverage.py data/raw/X.csv --skiprows 2
    python step3_coverage.py data/raw/X.json --array-key standard_charge_information

Appends one row per file to data/extract/coverage_report.csv with separate
device/procedure/other columns.
"""
import os
import re
import csv
import sys
import argparse
from collections import defaultdict

import ijson

from code_classify import classify_codes, BUCKETS
from mrf_io import detect_csv_encoding, open_json_binary


CHUNK_ROWS = 200_000
REPORT_PATH = os.path.join("data", "extract", "coverage_report.csv")

# CMS suppresses low-volume counts as a range string like "1 through 10"
# instead of a number, for privacy. Those are present but not statistically
# usable - worth tracking separately from a real numeric count.
NUMERIC_COUNT = re.compile(r"^\d+$")


def is_present(v):
    if v is None:
        return False
    s = str(v).strip()
    return s != "" and s.lower() != "nan"


def coverage_csv(path, skiprows):
    import pandas as pd

    counts = {b: defaultdict(int) for b in BUCKETS}
    total_all = 0
    has_negotiated_all = 0

    reader = pd.read_csv(path, skiprows=skiprows, dtype=str, chunksize=CHUNK_ROWS,
                          keep_default_na=False, encoding=detect_csv_encoding(path))

    code_cols = None
    negotiated_cols = None
    for chunk in reader:
        if code_cols is None:
            code_cols = sorted(
                int(re.match(r"code\|(\d+)$", c).group(1))
                for c in chunk.columns if re.match(r"code\|(\d+)$", c)
            )
            negotiated_cols = [c for c in chunk.columns
                                if c in ("standard_charge|negotiated_dollar",
                                         "standard_charge|negotiated_percentage",
                                         "standard_charge|negotiated_algorithm",
                                         "standard_charge_dollar")]

        total_all += len(chunk)

        median_present = chunk["median_amount"].apply(is_present) if "median_amount" in chunk else None
        numeric_count = (chunk["count"].apply(lambda v: bool(NUMERIC_COUNT.match(str(v).strip())))
                          if "count" in chunk.columns else None)
        if negotiated_cols:
            neg_present = chunk[negotiated_cols].apply(lambda col: col.apply(is_present)).any(axis=1)
            has_negotiated_all += int(neg_present.sum())

        pair_cols = [(f"code|{n}", f"code|{n}|type") for n in code_cols
                     if f"code|{n}" in chunk.columns and f"code|{n}|type" in chunk.columns]

        def row_bucket(row):
            pairs = [(row[c], row[t]) for c, t in pair_cols]
            return classify_codes(pairs)

        buckets = chunk.apply(row_bucket, axis=1)
        for b in BUCKETS:
            mask = buckets == b
            n = int(mask.sum())
            counts[b]["total"] += n
            if median_present is not None:
                allowed_mask = mask & median_present
                counts[b]["has_allowed"] += int(allowed_mask.sum())
                if numeric_count is not None:
                    counts[b]["has_allowed_numeric"] += int((allowed_mask & numeric_count).sum())

    return total_all, has_negotiated_all, counts


def coverage_json(path, array_key):
    counts = {b: defaultdict(int) for b in BUCKETS}
    total_all = 0
    has_negotiated_all = 0

    with open_json_binary(path) as f:
        items = ijson.items(f, f"{array_key}.item")
        for item in items:
            pairs = [(c.get("code", ""), c.get("type", "")) for c in item.get("code_information", [])]
            bucket = classify_codes(pairs)

            for charge in item.get("standard_charges", []):
                for payer in charge.get("payers_information", []):
                    total_all += 1
                    counts[bucket]["total"] += 1
                    if is_present(payer.get("standard_charge_dollar")) or \
                       is_present(payer.get("standard_charge_percentage")):
                        has_negotiated_all += 1
                    if is_present(payer.get("median_amount")):
                        counts[bucket]["has_allowed"] += 1
                        if NUMERIC_COUNT.match(str(payer.get("count", "")).strip()):
                            counts[bucket]["has_allowed_numeric"] += 1

    return total_all, has_negotiated_all, counts


def append_report(filename, total_all, has_negotiated_all, counts):
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    is_new = not os.path.exists(REPORT_PATH)
    with open(REPORT_PATH, "a", newline="") as f:
        w = csv.writer(f)
        if is_new:
            header = ["file", "total_entries", "has_negotiated"]
            for b in BUCKETS:
                header += [f"{b}_total", f"{b}_has_allowed", f"{b}_pct_allowed",
                           f"{b}_has_allowed_numeric", f"{b}_pct_allowed_numeric"]
            w.writerow(header)
        row = [filename, total_all, has_negotiated_all]
        for b in BUCKETS:
            t = counts[b]["total"]
            a = counts[b]["has_allowed"]
            n = counts[b]["has_allowed_numeric"]
            row += [t, a, round(100 * a / t, 4) if t else 0,
                    n, round(100 * n / t, 4) if t else 0]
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
        total_all, has_negotiated_all, counts = coverage_json(args.path, args.array_key)
    else:
        if args.skiprows is None:
            sys.exit("CSV input requires --skiprows")
        total_all, has_negotiated_all, counts = coverage_csv(args.path, args.skiprows)

    print(f"total entries       : {total_all:,}")
    print(f"has negotiated rate : {has_negotiated_all:,} ({100*has_negotiated_all/total_all:.2f}%)")
    print()
    for b in BUCKETS:
        t = counts[b]["total"]
        a = counts[b]["has_allowed"]
        n = counts[b]["has_allowed_numeric"]
        print(f"[{b}] total: {t:,}  has_allowed_amount: {a:,} ({100*a/t:.4f}% of {b})"
              if t else f"[{b}] total: 0")
        if t:
            print(f"[{b}]   of which numeric count: {n:,} ({100*n/t:.4f}% of {b})")

    append_report(os.path.basename(args.path), total_all, has_negotiated_all, counts)


if __name__ == "__main__":
    main()
