#!/usr/bin/env python3
"""
Contract-methodology extraction: what is each negotiated rate actually
based on (percent of billed charges, fee schedule / percent of Medicare,
case rate, per diem, other), and how is it *reported* (dollar, percentage,
algorithm text)?

Streams one raw file and writes aggregated counts (never raw rows) to
data/extract/methodology/<stem>.pkl for step7_methodology_report.py.

Every payer line is tagged with:
  - setting (inpatient / outpatient / both)
  - bucket (device / procedure / other, via code_classify - same split as step3)
  - methodology (standard_charge|methodology, lowercased)
  - valtype: which of dollar (D) / percentage (P) / algorithm (A) are filled
  - text flags over algorithm + notes: mentions Medicare, mentions billed
    charges, says the dollar is "estimated"
  - payer_name and the primary CPT / MS-DRG code (for like-with-like cuts)

Usage:
    python step6_methodology.py data/raw/X.csv --skiprows 2
    python step6_methodology.py data/raw/X.json --array-key standard_charge_information
"""
import os
import re
import sys
import pickle
import argparse
from collections import Counter

import ijson

from code_classify import classify_codes, DEVICE_HCPCS_PREFIXES
from mrf_io import open_json_binary


CHUNK_ROWS = 250_000
OUT_DIR = os.path.join("data", "extract", "methodology")

# What a percentage / formula is a percent *of*. Matched case-insensitively
# against algorithm + generic notes + payer notes, never the description.
# med: explicit reference to a Medicare rate/fee schedule ("150% of Medicare")
MEDICARE_RE = (r"medicare|\bmcr\b|\bcms\b|\bopps\b|\bipps\b|\bmpfs\b|rbrvs|"
               r"\bclfs\b|\bdmepos\b")
# grp: Medicare-style grouper (APC / MS-DRG weights x a payer base rate) -
# Medicare's structure, not necessarily Medicare's price
GROUPER_RE = r"\bapc\b|ms-?drg|\bdrg\b|\beapg\b|\bapr-?drg\b"
# lesser: lesser-of-charges clause - caps payment at billed charges, does
# not make the contract itself percent-of-charges
LESSER_RE = r"lesser|lower of|not to exceed charges"
# "Gross Charge Type: Pharmacy" (HCA boilerplate) must not count, so match
# billed-charge phrasing, not the bare word "charge".
CHARGES_RE = (r"billed|%\s*bc\b|\bpoc\b|percent\s+of\s+(?:total\s+|gross\s+)?charges?|"
              r"%\s*(?:of\s+)?(?:total\s+|gross\s+|billed\s+|covered\s+)?charges?\b")
ESTIMATED_RE = r"estimat"
# cpd: case-rate / per-diem components written into an algorithm
CASE_RE = r"case[\s-]?rate|per[\s-]?diem"
# Stop-loss / outlier / lesser-of clauses mention charges without making the
# base payment percent-of-charges. Remove them before testing CHARGES_RE.
SIDE_CLAUSE_RE = (r"\[[^\]]*(?:stop[\s-]?loss|lesser|lower of|outlier|threshold)[^\]]*\]|"
                  r"(?:stop[\s-]?loss|lesser of|lesser than|lower of|outlier)[^;|\]]*")
# HCPCS Level I (= CPT, incl. Cat III ...T and PLA ...U) labeled as HCPCS
LEVEL1_RE = r"^\d{4}[0-9TU]$"

DIGITS_RE = r"\d+(?:[.,]\d+)*"
NOTE_CAP = 20_000  # prune note-pattern counters past this many distinct keys


FLAG_RES = [("med", MEDICARE_RE), ("grp", GROUPER_RE), ("chg", CHARGES_RE),
             ("les", LESSER_RE), ("est", ESTIMATED_RE), ("cpd", CASE_RE)]
FLAGS = [f for f, _ in FLAG_RES]
MAIN_KEY = ["setting", "bucket", "meth", "vt"] + FLAGS + ["hm"]


def add_flags(df, text):
    core = text.str.replace(SIDE_CLAUSE_RE, " ", regex=True)
    for f, rx in FLAG_RES:
        df[f] = (core if f == "chg" else text).str.contains(rx, regex=True)


def present(s):
    """Vectorized: non-blank string."""
    return s.str.strip().ne("") & s.str.lower().ne("nan")


def valtype_vec(d, p, a):
    return (d.map({True: "D", False: ""}) + p.map({True: "P", False: ""})
            + a.map({True: "A", False: ""})).replace("", "none")


def prune(counter):
    if len(counter) > NOTE_CAP:
        keep = counter.most_common(NOTE_CAP // 4)
        counter.clear()
        counter.update(dict(keep))


def new_state():
    return {
        "main": Counter(),      # MAIN_KEY tuple
        "payer": Counter(),     # (payer, setting, bucket, has_code, meth, valtype)
        "code": Counter(),      # (code_type, code, setting, meth, valtype)
        "notes": {},            # meth -> Counter(normalized note text)
        "rows_total": 0,        # all rows incl. gross/cash-only rows
        "rows_payer": 0,        # rows with a payer_name
        "meta": {},
    }


def add_notes(state, meth_series, text_series):
    norm = (text_series.str.replace(DIGITS_RE, "#", regex=True)
            .str.replace(r"\s+", " ", regex=True).str.strip().str.slice(0, 160))
    for (m, t), n in norm.groupby([meth_series, norm]).size().items():
        c = state["notes"].setdefault(m, Counter())
        c[t] += int(n)
    for c in state["notes"].values():
        prune(c)


# ---------------------------------------------------------------- CSV ----
def read_csv_meta(path):
    import csv
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        r = csv.reader(f)
        keys = next(r)
        vals = next(r)
    meta = {k.strip().lower(): v for k, v in zip(keys, vals) if k}
    return {"hospital_name": meta.get("hospital_name"), "last_updated_on": meta.get("last_updated_on"),
            "version": meta.get("version"), "format": "csv"}


def run_csv(path, skiprows, state):
    import pandas as pd

    state["meta"] = read_csv_meta(path)
    reader = pd.read_csv(path, skiprows=skiprows, dtype=str, chunksize=CHUNK_ROWS,
                         keep_default_na=False, encoding="utf-8-sig",
                         encoding_errors="replace", low_memory=False)
    pairs = None
    for chunk in reader:
        chunk.columns = [c.strip() for c in chunk.columns]
        state["rows_total"] += len(chunk)
        if pairs is None:
            nums = sorted(int(m.group(1)) for c in chunk.columns
                          if (m := re.match(r"code\|(\d+)$", c)))
            pairs = [(f"code|{n}", f"code|{n}|type") for n in nums
                     if f"code|{n}|type" in chunk.columns]
            state["meta"]["columns"] = list(chunk.columns)

        col = lambda name: chunk[name] if name in chunk.columns else pd.Series("", index=chunk.index)
        chunk = chunk[present(col("payer_name"))]
        if chunk.empty:
            continue
        col = lambda name: chunk[name] if name in chunk.columns else pd.Series("", index=chunk.index)
        state["rows_payer"] += len(chunk)

        # bucket: device > procedure > other (mirrors code_classify)
        is_dev = pd.Series(False, index=chunk.index)
        is_proc = pd.Series(False, index=chunk.index)
        pcode = pd.Series("", index=chunk.index)
        ptype = pd.Series("", index=chunk.index)
        for c, t in pairs:
            code = chunk[c].str.strip().str.upper()
            typ = chunk[t].str.strip().str.upper()
            is_dev |= (typ == "HCPCS") & code.str[:1].isin(DEVICE_HCPCS_PREFIXES)
            is_proc |= typ.isin(["CPT", "MS-DRG"])
            lvl1 = typ.isin(["CPT", "HCPCS"]) & code.str.match(LEVEL1_RE)
            pm = lvl1 | (typ == "MS-DRG")
            fill = pm & (pcode == "")
            pcode = pcode.mask(fill, code)
            ptype = ptype.mask(fill, typ.mask(lvl1, "CPT"))
        bucket = pd.Series("other", index=chunk.index).mask(is_proc, "procedure").mask(is_dev, "device")

        setting = col("setting").str.strip().str.lower()
        meth = col("standard_charge|methodology").str.strip().str.lower().replace("", "(blank)")
        d = present(col("standard_charge|negotiated_dollar"))
        p = present(col("standard_charge|negotiated_percentage"))
        alg = col("standard_charge|negotiated_algorithm")
        a = present(alg)
        vt = valtype_vec(d, p, a)
        text = (alg + " | " + col("additional_generic_notes") + " | "
                + col("additional_payer_notes")).str.lower()
        hasmed = present(col("median_amount"))
        payer = col("payer_name").str.strip()

        df = pd.DataFrame({"setting": setting, "bucket": bucket, "meth": meth, "vt": vt, "hm": hasmed,
                           "payer": payer, "pt": ptype, "pc": pcode})
        add_flags(df, text)
        for k, n in df.groupby(MAIN_KEY).size().items():
            state["main"][k] += int(n)
        df["hc"] = df["pc"] != ""
        for k, n in df.groupby(["payer", "setting", "bucket", "hc", "meth", "vt"]).size().items():
            state["payer"][k] += int(n)
        pr = df[df["pc"] != ""]
        for k, n in pr.groupby(["pt", "pc", "setting", "meth", "vt"]).size().items():
            state["code"][k] += int(n)
        add_notes(state, meth, text.str.slice(0, 400))


# --------------------------------------------------------------- JSON ----
def run_json(path, array_key, state):
    import pandas as pd

    with open_json_binary(path) as f:
        head = {}
        for prefix, event, value in ijson.parse(f):
            if prefix in ("hospital_name", "last_updated_on", "version") and event == "string":
                head[prefix] = value
            if len(head) == 3 or prefix == array_key:
                break
    state["meta"] = dict(head, format="json")

    buf = []

    def flush():
        if not buf:
            return
        df = pd.DataFrame(buf, columns=["setting", "bucket", "meth", "d", "p", "a", "text",
                                        "hm", "payer", "pt", "pc"])
        buf.clear()
        df["vt"] = valtype_vec(df["d"], df["p"], df["a"])
        add_flags(df, df["text"])
        for k, n in df.groupby(MAIN_KEY).size().items():
            state["main"][k] += int(n)
        df["hc"] = df["pc"] != ""
        for k, n in df.groupby(["payer", "setting", "bucket", "hc", "meth", "vt"]).size().items():
            state["payer"][k] += int(n)
        pr = df[df["pc"] != ""]
        for k, n in pr.groupby(["pt", "pc", "setting", "meth", "vt"]).size().items():
            state["code"][k] += int(n)
        add_notes(state, df["meth"], df["text"].str.slice(0, 400))

    def p_(v):
        return v is not None and str(v).strip() != ""

    with open_json_binary(path) as f:
        for item in ijson.items(f, f"{array_key}.item"):
            codes = [(str(c.get("code", "")).strip().upper(), str(c.get("type", "")).strip().upper())
                     for c in item.get("code_information", [])]
            bucket = classify_codes(codes)
            pt = pc = ""
            for c, t in codes:
                if t == "MS-DRG" or (t in ("CPT", "HCPCS") and re.match(LEVEL1_RE, c)):
                    pc, pt = c, ("MS-DRG" if t == "MS-DRG" else "CPT")
                    break
            for charge in item.get("standard_charges", []):
                state["rows_total"] += 1
                setting = str(charge.get("setting", "")).strip().lower()
                gnotes = str(charge.get("additional_generic_notes", "") or "")
                for py in charge.get("payers_information", []) or []:
                    state["rows_payer"] += 1
                    alg = str(py.get("standard_charge_algorithm", "") or "")
                    text = f"{alg} | {gnotes} | {py.get('additional_payer_notes', '') or ''}".lower()
                    meth = str(py.get("methodology", "") or "").strip().lower() or "(blank)"
                    buf.append((setting, bucket, meth,
                                p_(py.get("standard_charge_dollar")),
                                p_(py.get("standard_charge_percentage")),
                                p_(alg), text, p_(py.get("median_amount")),
                                str(py.get("payer_name", "")).strip(), pt, pc))
            if len(buf) >= CHUNK_ROWS:
                flush()
    flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--skiprows", type=int, default=None)
    ap.add_argument("--array-key", type=str, default=None)
    args = ap.parse_args()

    state = new_state()
    if args.path.lower().endswith(".json"):
        if not args.array_key:
            sys.exit("JSON input requires --array-key")
        run_json(args.path, args.array_key, state)
    else:
        if args.skiprows is None:
            sys.exit("CSV input requires --skiprows")
        run_csv(args.path, args.skiprows, state)

    state["meta"]["file"] = os.path.basename(args.path)
    state["meta"]["file_mb"] = round(os.path.getsize(args.path) / 1e6, 1)
    os.makedirs(OUT_DIR, exist_ok=True)
    stem = os.path.splitext(os.path.basename(args.path))[0]
    with open(os.path.join(OUT_DIR, f"{stem}.pkl"), "wb") as f:
        pickle.dump(state, f)
    print(f"{stem}: rows {state['rows_total']:,}  payer rows {state['rows_payer']:,}")


if __name__ == "__main__":
    main()
