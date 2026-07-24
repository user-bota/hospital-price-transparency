#!/usr/bin/env python3
"""
Inspect a raw CMS hospital price-transparency file before filtering.

CSV: prints the first 12 raw lines, guesses which row is the real header
(CMS templates stack 2-3 metadata rows above the real columns), and shows
a few parsed rows using that guess. Prints SKIPROWS: N at the bottom.

JSON: streams the file (never loads it whole) to find the top-level key
that holds the array of charge records, then prints a couple of sample
records. Prints ARRAY KEY: <name> at the bottom.
"""
import sys
import csv
import json
import argparse

import ijson

from mrf_io import open_json_binary


HEADER_HINTS = [
    "code", "description", "charge", "payer", "rate", "price",
    "plan", "cpt", "hcpcs", "drg", "ndc", "rev", "setting",
    "min", "max", "gross", "cash", "de-identified", "negotiated",
]


def sniff_csv(path, n_preview=12):
    print(f"--- first {n_preview} raw lines ---")
    raw_lines = []
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        for i, line in enumerate(f):
            if i >= n_preview:
                break
            raw_lines.append(line.rstrip("\n"))
            print(f"{i:2d}: {line.rstrip()[:200]}")

    # Guess header row: the first row (within preview) whose comma-split
    # fields look like column names (many hint words, not mostly numeric,
    # and has more than one field).
    best_idx = 0
    best_score = -1
    for i, line in enumerate(raw_lines):
        fields = next(csv.reader([line]))
        if len(fields) < 2:
            continue
        lower_fields = [f.strip().strip('"').lower() for f in fields]
        hint_score = sum(
            1 for f in lower_fields if any(h in f for h in HEADER_HINTS)
        )
        numeric_score = sum(
            1 for f in lower_fields if f.replace(".", "", 1).isdigit()
        )
        score = hint_score * 2 - numeric_score + (len(fields) > 3)
        if score > best_score:
            best_score = score
            best_idx = i

    print(f"\n--- guessed header row: {best_idx} ---")
    print(raw_lines[best_idx][:300])

    print(f"\n--- sample rows with skiprows={best_idx} ---")
    try:
        import pandas as pd
        df = pd.read_csv(path, skiprows=best_idx, nrows=5, dtype=str)
        print(df.to_string())
        print(f"\ncolumns: {list(df.columns)}")
    except Exception as e:
        print(f"(could not parse preview with pandas: {e})")

    print(f"\nSKIPROWS: {best_idx}")


def sniff_json(path, n_preview=2):
    # Walk top-level keys without loading the whole file, find the one that is
    # an array of *objects* (arrays of plain strings, like location_name,
    # don't count — we want the charge-records array). Some files carry a
    # second top-level array (e.g. modifier_information) ahead of the real
    # one in file order, so collect every object-array candidate rather than
    # stopping at the first, and prefer the canonical CMS key name if seen.
    PREFERRED = "standard_charge_information"
    candidates = []
    pending_key = None
    array_depth = 0
    seen_item_for_pending = False
    with open_json_binary(path) as f:
        for prefix, event, value in ijson.parse(f):
            if pending_key is None:
                if event == "start_array" and prefix and "." not in prefix:
                    pending_key = prefix
                    array_depth = 1
                    seen_item_for_pending = False
                continue
            if event == "start_array":
                array_depth += 1
            elif event == "end_array":
                array_depth -= 1
                if array_depth == 0:
                    pending_key = None
            elif event == "start_map" and not seen_item_for_pending and prefix == f"{pending_key}.item":
                candidates.append(pending_key)
                seen_item_for_pending = True
                if pending_key == PREFERRED:
                    break  # canonical key confirmed - no need to scan further

    if not candidates:
        print("Could not find a top-level array key. Dumping first 2000 chars instead:")
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            print(f.read(2000))
        return

    array_key = PREFERRED if PREFERRED in candidates else candidates[0]
    print(f"--- top-level array key candidates: {candidates} ---")
    print(f"--- using: {array_key} ---\n")

    print(f"--- first {n_preview} records from '{array_key}' ---")
    with open_json_binary(path) as f:
        items = ijson.items(f, f"{array_key}.item")
        for i, item in enumerate(items):
            if i >= n_preview:
                break
            print(json.dumps(item, indent=2, default=str)[:1500])
            print("...\n")

    print(f"ARRAY KEY: {array_key}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    args = ap.parse_args()

    if args.path.lower().endswith(".json"):
        sniff_json(args.path)
    else:
        sniff_csv(args.path)


if __name__ == "__main__":
    main()
