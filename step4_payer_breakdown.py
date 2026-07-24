#!/usr/bin/env python3
"""
Payer decomposition of allowed-amount (median_amount-populated) rows,
file-wide - not restricted to the target-code subset.

This is the test for the public/safety-net mechanism: if allowed-amount
reporting is driven by Medicaid MCO percentage-of-charge arrangements, the
populated rows should concentrate in Medicaid-managed-care payers (Superior,
Amerigroup, Molina, Parkland Community Health Plan, etc.), not spread evenly
across commercial payers (BCBS, UHC, Aetna, Cigna). Don't write the
mechanism into the draft until this actually runs - same discipline that
caught the C1713 device-code artifact.

Usage:
    python step4_payer_breakdown.py data/raw/X.csv --skiprows 2
    python step4_payer_breakdown.py data/raw/X.json --array-key standard_charge_information
"""
import re
import sys
import argparse
from collections import Counter

import ijson

from mrf_io import detect_csv_encoding, open_json_binary


CHUNK_ROWS = 200_000

# Rough classifier for "is this payer line a Medicaid managed-care org"
# vs a mainstream commercial payer. Matched case-insensitively against
# payer_name (and, for MCOs that also run Medicare Advantage/Exchange
# products under the same brand, plan_name helps disambiguate).
MEDICAID_MCO_HINTS = [
    "superior", "amerigroup", "molina", "parkland community health",
    "community first", "driscoll", "cook children", "texas children",
    "aetna better health", "wellpoint", "sendero", "medicaid",
]


def is_present(v):
    if v is None:
        return False
    s = str(v).strip()
    return s != "" and s.lower() != "nan"


def is_medicaid_mco(payer_name, plan_name):
    text = f"{payer_name or ''} {plan_name or ''}".lower()
    if "medicaid" in text:
        return True
    return any(hint in text for hint in MEDICAID_MCO_HINTS)


def breakdown_csv(path, skiprows):
    import pandas as pd

    payer_counts = Counter()
    payer_plan_counts = Counter()
    total_allowed = 0
    medicaid_count = 0

    reader = pd.read_csv(path, skiprows=skiprows, dtype=str, chunksize=CHUNK_ROWS,
                          keep_default_na=False, encoding=detect_csv_encoding(path))

    for chunk in reader:
        if "median_amount" not in chunk.columns:
            continue
        mask = chunk["median_amount"].apply(is_present)
        allowed = chunk[mask]
        if len(allowed) == 0:
            continue
        total_allowed += len(allowed)
        for payer, plan in zip(allowed.get("payer_name", []), allowed.get("plan_name", [])):
            payer_counts[payer] += 1
            payer_plan_counts[(payer, plan)] += 1
            if is_medicaid_mco(payer, plan):
                medicaid_count += 1

    return total_allowed, medicaid_count, payer_counts, payer_plan_counts


def breakdown_json(path, array_key):
    payer_counts = Counter()
    payer_plan_counts = Counter()
    total_allowed = 0
    medicaid_count = 0

    with open_json_binary(path) as f:
        items = ijson.items(f, f"{array_key}.item")
        for item in items:
            for charge in item.get("standard_charges", []):
                for payer in charge.get("payers_information", []):
                    if is_present(payer.get("median_amount")):
                        total_allowed += 1
                        pname = payer.get("payer_name", "")
                        plname = payer.get("plan_name", "")
                        payer_counts[pname] += 1
                        payer_plan_counts[(pname, plname)] += 1
                        if is_medicaid_mco(pname, plname):
                            medicaid_count += 1

    return total_allowed, medicaid_count, payer_counts, payer_plan_counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--skiprows", type=int, default=None)
    ap.add_argument("--array-key", type=str, default=None)
    args = ap.parse_args()

    if args.path.lower().endswith(".json"):
        if args.array_key is None:
            sys.exit("JSON input requires --array-key")
        total_allowed, medicaid_count, payer_counts, payer_plan_counts = breakdown_json(args.path, args.array_key)
    else:
        if args.skiprows is None:
            sys.exit("CSV input requires --skiprows")
        total_allowed, medicaid_count, payer_counts, payer_plan_counts = breakdown_csv(args.path, args.skiprows)

    print(f"total allowed-amount rows: {total_allowed:,}")
    if total_allowed == 0:
        return
    print(f"Medicaid-MCO-flagged rows: {medicaid_count:,} ({100*medicaid_count/total_allowed:.2f}%)")
    print(f"non-Medicaid rows        : {total_allowed - medicaid_count:,} ({100*(total_allowed-medicaid_count)/total_allowed:.2f}%)")
    print()
    print("=== top payers by allowed-amount row count ===")
    for payer, n in payer_counts.most_common(20):
        flag = " [MEDICAID-MCO]" if is_medicaid_mco(payer, "") else ""
        print(f"{n:>10,}  ({100*n/total_allowed:5.2f}%)  {payer}{flag}")
    print()
    print("=== top payer+plan combos ===")
    for (payer, plan), n in payer_plan_counts.most_common(15):
        print(f"{n:>10,}  ({100*n/total_allowed:5.2f}%)  {payer} / {plan}")


if __name__ == "__main__":
    main()
