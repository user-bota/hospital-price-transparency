#!/usr/bin/env python3
"""
Filter a raw CMS hospital price-transparency file down to a target list of
service codes, streaming so a 1GB+ source file is never held in memory at
once. Output goes to data/extract/<same-stem>.csv.

Usage:
    python step5_filter.py data/raw/X.csv --skiprows 2
    python step5_filter.py data/raw/X.json --array-key standard_charge_information

Edit TARGET_CODES below to change the service list. Nothing else needs to
change.
"""
import os
import re
import csv
import sys
import argparse

import ijson

from code_classify import classify_codes
from mrf_io import detect_csv_encoding, open_json_binary


# --- your service list. Edit here, nothing else. -------------------------
# Categories matter: a hospital's file only carries the categories it
# actually bills. facility_outpatient codes should show up in essentially
# every file. inpatient_drg codes only show up in files that include
# inpatient charges at all. Professional-fee E/M codes (99213/99214) are
# deliberately excluded entirely - hospital facility MRFs never carry
# professional codes, so leaving them in would just accumulate a column
# of misleading "missing" zeros at every single hospital.
TARGET_CODES = {
    "facility_outpatient": [
        "45378",  # colonoscopy, diagnostic
        "45380",  # colonoscopy w/ biopsy
        "70551",  # MRI brain w/o contrast
        "70553",  # MRI brain w/ and w/o contrast
        "74177",  # CT abdomen/pelvis w/ contrast
        "80053",  # comprehensive metabolic panel
        "85025",  # CBC w/ differential
        "29881",  # knee arthroscopy w/ meniscectomy
        "66984",  # cataract surgery w/ IOL
    ],
    "inpatient_drg": [
        "470",    # MS-DRG: major joint replacement
        "247",    # MS-DRG: PTCA w/ drug-eluting stent
    ],
}
# ---------------------------------------------------------------------------

ALL_CODES = [c for codes in TARGET_CODES.values() for c in codes]

CHUNK_ROWS = 200_000
REPORT_PATH = os.path.join("data", "extract", "extract_report.csv")


def build_pattern(codes):
    # token boundaries so "470" doesn't match "4701" or "10470"
    escaped = [re.escape(c) for c in codes]
    return re.compile(r"(?<![0-9A-Za-z])(" + "|".join(escaped) + r")(?![0-9A-Za-z])")


def codes_in_text(text, pattern):
    return set(m.group(1) for m in pattern.finditer(text))


def applicable_categories(settings_seen):
    settings_seen = {s.strip().lower() for s in settings_seen}
    applicable = set()
    if "outpatient" in settings_seen or "both" in settings_seen:
        applicable.add("facility_outpatient")
    if "inpatient" in settings_seen or "both" in settings_seen:
        applicable.add("inpatient_drg")
    return applicable


def filter_csv(path, skiprows, out_path):
    import pandas as pd

    codes_set = set(ALL_CODES)
    pattern = build_pattern(ALL_CODES)  # fallback only, see below
    found_codes = set()
    settings_seen = set()
    rows_scanned = 0
    rows_kept = 0

    reader = pd.read_csv(path, skiprows=skiprows, dtype=str, chunksize=CHUNK_ROWS,
                          keep_default_na=False, encoding=detect_csv_encoding(path))

    header_written = False
    code_pair_cols = None
    for chunk in reader:
        rows_scanned += len(chunk)
        if "setting" in chunk.columns:
            settings_seen.update(chunk["setting"].unique())

        if code_pair_cols is None:
            nums = sorted(int(re.match(r"code\|(\d+)$", c).group(1))
                          for c in chunk.columns if re.match(r"code\|(\d+)$", c))
            code_pair_cols = [(f"code|{n}", f"code|{n}|type") for n in nums
                              if f"code|{n}" in chunk.columns and f"code|{n}|type" in chunk.columns]

        if code_pair_cols:
            # match only within actual code columns - a whole-row text
            # search lets a short code like "470" match the "470" inside a
            # dollar figure like "470.82", since "." isn't a word character
            # and satisfies the token-boundary check. Exact match against
            # known code columns has no such false-positive path.
            mask = pd.Series(False, index=chunk.index)
            for code_col, type_col in code_pair_cols:
                mask = mask | chunk[code_col].isin(codes_set)
        else:
            # no recognizable code|N columns - fall back to whole-row text
            # search (less precise, but better than nothing on an unknown layout)
            row_text = chunk.astype(str).agg(" ".join, axis=1)
            mask = row_text.apply(lambda t: bool(pattern.search(t)))

        kept = chunk[mask].copy()
        if len(kept):
            if code_pair_cols:
                for code_col, _ in code_pair_cols:
                    found_codes.update(kept[code_col][kept[code_col].isin(codes_set)])
            else:
                for t in row_text[mask]:
                    found_codes.update(codes_in_text(t, pattern))
            # tag every kept row with device/procedure/other — never blend
            # a chargemaster SKU count back into a procedure-level number
            kept["code_category"] = kept.apply(
                lambda row: classify_codes([(row[c], row[t]) for c, t in code_pair_cols]), axis=1) \
                if code_pair_cols else "unknown"
            kept.to_csv(out_path, mode="a" if header_written else "w",
                        header=not header_written, index=False)
            header_written = True
            rows_kept += len(kept)

    if not header_written:
        # still create an empty file with just the source columns, so
        # downstream steps don't choke on a missing file
        open(out_path, "w").close()

    return rows_scanned, rows_kept, found_codes, settings_seen


def filter_json(path, array_key, out_path):
    pattern = build_pattern(ALL_CODES)
    found_codes = set()
    settings_seen = set()
    rows_scanned = 0
    rows_kept = 0

    fieldnames = [
        "description", "code", "code_type", "code_category", "setting",
        "gross_charge", "discounted_cash", "minimum", "maximum",
        "payer_name", "plan_name",
        "standard_charge_dollar", "standard_charge_percentage",
        "standard_charge_algorithm",
        "median_amount", "10th_percentile", "90th_percentile", "count",
        "methodology", "additional_payer_notes",
    ]

    with open_json_binary(path) as f, open(out_path, "w", newline="", encoding="utf-8") as out_f:
        writer = csv.DictWriter(out_f, fieldnames=fieldnames)
        writer.writeheader()

        items = ijson.items(f, f"{array_key}.item")
        for item in items:
            rows_scanned += 1
            codes = [(c.get("code", ""), c.get("type", ""))
                     for c in item.get("code_information", [])]
            matched = [c for c, _ in codes if pattern.search(str(c))]

            for charge in item.get("standard_charges", []):
                setting = charge.get("setting", "")
                if setting:
                    settings_seen.add(setting)

            if not matched:
                continue

            found_codes.update(matched)
            description = item.get("description", "")
            # classified once per service record - never per payer-line, so
            # a "part" (device code) can never get silently relabeled as a
            # "procedure" depending on which payer happens to be iterated
            code_category = classify_codes(codes)

            for charge in item.get("standard_charges", []):
                setting = charge.get("setting", "")
                gross_charge = charge.get("gross_charge", "")
                discounted_cash = charge.get("discounted_cash", "")
                minimum = charge.get("minimum", "")
                maximum = charge.get("maximum", "")
                payers = charge.get("payers_information", []) or [{}]
                for payer in payers:
                    for code, code_type in codes:
                        if code not in matched:
                            continue
                        writer.writerow({
                            "description": description,
                            "code": code,
                            "code_type": code_type,
                            "code_category": code_category,
                            "setting": setting,
                            "gross_charge": gross_charge,
                            "discounted_cash": discounted_cash,
                            "minimum": minimum,
                            "maximum": maximum,
                            "payer_name": payer.get("payer_name", ""),
                            "plan_name": payer.get("plan_name", ""),
                            "standard_charge_dollar": payer.get("standard_charge_dollar", ""),
                            "standard_charge_percentage": payer.get("standard_charge_percentage", ""),
                            "standard_charge_algorithm": payer.get("standard_charge_algorithm", ""),
                            "median_amount": payer.get("median_amount", ""),
                            "10th_percentile": payer.get("10th_percentile", ""),
                            "90th_percentile": payer.get("90th_percentile", ""),
                            "count": payer.get("count", ""),
                            "methodology": payer.get("methodology", ""),
                            "additional_payer_notes": payer.get("additional_payer_notes", ""),
                        })
                        rows_kept += 1

            if rows_scanned % CHUNK_ROWS == 0:
                out_f.flush()

    return rows_scanned, rows_kept, found_codes, settings_seen


def append_report(filename, rows_scanned, rows_kept, found_codes, applicable, in_size, out_size):
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    is_new = not os.path.exists(REPORT_PATH)
    relevant_codes = [c for cat in applicable for c in TARGET_CODES[cat]]
    with open(REPORT_PATH, "a", newline="") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(["file", "rows_scanned", "rows_kept", "categories_applicable",
                        "codes_found", "codes_applicable", "in_mb", "out_mb", "shrink_x"])
        shrink = (in_size / out_size) if out_size else float("inf")
        w.writerow([
            filename, rows_scanned, rows_kept, ";".join(sorted(applicable)),
            len(found_codes & set(relevant_codes)), len(relevant_codes),
            round(in_size / 1e6, 3), round(out_size / 1e6, 3), round(shrink, 1),
        ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--skiprows", type=int, default=None, help="CSV: header row index from step4")
    ap.add_argument("--array-key", type=str, default=None, help="JSON: array key from step4")
    args = ap.parse_args()

    os.makedirs(os.path.join("data", "extract"), exist_ok=True)
    stem = os.path.splitext(os.path.basename(args.path))[0]
    out_path = os.path.join("data", "extract", f"{stem}.csv")

    if args.path.lower().endswith(".json"):
        if args.array_key is None:
            sys.exit("JSON input requires --array-key (run step4_inspect.py first)")
        rows_scanned, rows_kept, found_codes, settings_seen = filter_json(args.path, args.array_key, out_path)
    else:
        if args.skiprows is None:
            sys.exit("CSV input requires --skiprows (run step4_inspect.py first)")
        rows_scanned, rows_kept, found_codes, settings_seen = filter_csv(args.path, args.skiprows, out_path)

    applicable = applicable_categories(settings_seen)
    not_applicable = set(TARGET_CODES) - applicable

    in_size = os.path.getsize(args.path)
    out_size = os.path.getsize(out_path) if os.path.exists(out_path) else 0

    print(f"rows scanned : {rows_scanned:,}")
    print(f"rows kept    : {rows_kept:,}")
    print(f"settings seen: {sorted(settings_seen)}")
    print()

    for cat, codes in TARGET_CODES.items():
        if cat not in applicable:
            print(f"[{cat}] N/A for this file (no {cat.split('_')[0]} data present) - not scored: {codes}")
            continue
        found_here = [c for c in codes if c in found_codes]
        missing_here = [c for c in codes if c not in found_codes]
        print(f"[{cat}] found {len(found_here)}/{len(codes)}  {found_here}")
        if missing_here:
            print(f"[{cat}] MISSING: {missing_here}")

    print(f"\nsize         : {in_size/1e6:.2f}MB -> {out_size/1e6:.2f}MB")

    append_report(os.path.basename(args.path), rows_scanned, rows_kept, found_codes, applicable, in_size, out_size)

    if rows_kept == 0:
        print("\n*** ZERO ROWS KEPT. Do not delete the source file. ***")
        print("*** Re-inspect the raw file and fix TARGET_CODES / the regex. ***")


if __name__ == "__main__":
    main()
