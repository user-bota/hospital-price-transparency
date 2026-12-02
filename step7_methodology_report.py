#!/usr/bin/env python3
"""
Reads data/extract/methodology/*.pkl (from step6_methodology.py) and prints
the five methodology checks:

  1. What is the percentage a percent of? (charges vs Medicare), by hospital
  2. Methodology mix, big systems vs small - pooled AND hospital-weighted
  3. Dollar rows: real flat contract, or a percentage converted to dollars?
  4. Like with like: common codes, by setting, within the same insurer
  5. Data quality: rows per hospital, dates/versions, blank/"other" methodology

Also writes the tables as CSVs next to the pickles.
"""
import os
import re
import glob
import pickle
from collections import Counter, defaultdict

import pandas as pd

from step6_methodology import MAIN_KEY, FLAGS

IN_DIR = os.path.join("data", "extract", "methodology")

# file-name prefix -> (short name, contracting entity, system beds)
# beds as used in make_chart.py; group cut at the 1,800 -> 4,250 gap
HOSPITALS = {
    "62-1682198": ("MC Dallas", "HCA", 50577),
    "62-1682202": ("MC Fort Worth", "HCA", 50577),
    "62-1682203": ("MC Plano", "HCA", 50577),
    "751837454": ("Baylor UMC", "BSW", 5000),
    "751047527": ("THR Presby Dallas", "THR", 4250),
    "752770738": ("THR Presby Plano", "THR", 4250),
    "750800661_MethodistDallas": ("Methodist Dallas", "Methodist", 1800),
    "750800661_MethodistCharlton": ("Methodist Charlton", "Methodist", 1800),
    "753175630": ("UT Southwestern", "UTSW", 875),
    "75-6000439": ("JPS", "Public", 782),
    "756004221": ("Parkland", "Public", 782),
    "452694620": ("Huguley", "Huguley", 300),
}
BIG_CUTOFF = 4000

PAYER_FAMILIES = [
    ("Aetna", r"aetna"),
    ("BCBS", r"blue\s*cross|bcbs|\bblue\b|anthem|\bhcsc\b"),
    ("UnitedHealthcare", r"united\s*health|\buhc\b|\bumr\b|optum"),
    ("Cigna", r"cigna"),
    ("Humana", r"humana"),
    ("Molina", r"molina"),
    ("Superior/Centene/Ambetter", r"superior|centene|ambetter|wellcare"),
    ("Wellpoint/Amerigroup", r"wellpoint|amerigroup"),
    ("BSW Health Plan", r"scott\s*(&|and)?\s*white|bswhp"),
]


def payer_family(name):
    n = (name or "").lower()
    for fam, rx in PAYER_FAMILIES:
        if re.search(rx, n):
            return fam
    return "Other"


def hospital_for(stem):
    for prefix, info in HOSPITALS.items():
        if stem.startswith(prefix):
            return info
    raise KeyError(stem)


def load():
    states = {}
    for p in sorted(glob.glob(os.path.join(IN_DIR, "*.pkl"))):
        stem = os.path.splitext(os.path.basename(p))[0]
        with open(p, "rb") as f:
            states[hospital_for(stem)[0]] = (hospital_for(stem), pickle.load(f))
    return states


def main_frame(states):
    recs = []
    for name, ((_, entity, beds), s) in states.items():
        for k, n in s["main"].items():
            recs.append(dict(zip(MAIN_KEY, k), hospital=name, entity=entity, beds=beds, n=n))
    df = pd.DataFrame(recs)
    df["group"] = df["beds"].map(lambda b: "big" if b >= BIG_CUTOFF else "small")
    df["meth"] = df["meth"].map(canon_meth)
    return df


def canon_meth(m):
    m = (m or "").strip().lower()
    if m in ("percent of total billed charges", "case rate", "per diem", "fee schedule", "other", "(blank)"):
        return m
    if "percent" in m and "charge" in m:
        return "percent of total billed charges"
    return m


def basis(row):
    """What a formula/percentage row is a percent OF, from methodology + text.
    chg is computed with stop-loss / lesser-of / outlier clauses removed."""
    other_base = row["med"] or row["grp"] or row["cpd"]
    if row["meth"] == "percent of total billed charges" or (row["chg"] and not other_base):
        return "% of charges"
    if row["chg"]:
        return "mixed: % charges + DRG/case/Medicare"
    if row["med"]:
        return "% of Medicare"
    if row["grp"] or row["cpd"] or row["meth"] in ("case rate", "per diem"):
        return "DRG/APC/case/per diem (base unstated)"
    return "unstated"


def shares(df, by, col, weight="n"):
    t = df.groupby(by + [col])[weight].sum()
    return (t / t.groupby(level=list(range(len(by)))).transform("sum")).unstack(col).fillna(0)


def hospital_weighted(df, group_col, col):
    """Mean of per-hospital shares: each hospital counts once."""
    per_h = shares(df, ["hospital"], col)
    g = df.drop_duplicates("hospital").set_index("hospital")[group_col]
    return per_h.groupby(g).mean()


def pct(x):
    return (x * 100).round(1)


def section(title):
    print("\n" + "=" * 100 + f"\n{title}\n" + "=" * 100)


def main():
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    pd.set_option("display.max_rows", 200)
    states = load()
    df = main_frame(states)
    order = [v[0] for v in HOSPITALS.values() if v[0] in states]
    out = {}

    # -------------------------------------------------------------- 5 ----
    section("5. DATA QUALITY - rows per hospital, file dates, template, blank/other methodology")
    q = []
    total_payer = sum(s["rows_payer"] for _, s in states.values())
    for name in order:
        (_, entity, beds), s = states[name]
        sub = df[df.hospital == name]
        n = sub.n.sum()
        q.append({
            "hospital": name, "entity": entity, "beds": beds,
            "updated": s["meta"].get("last_updated_on"), "version": s["meta"].get("version"),
            "format": s["meta"].get("format"), "file_mb": s["meta"].get("file_mb"),
            "payer_rows": s["rows_payer"], "pct_of_pooled": round(100 * s["rows_payer"] / total_payer, 1),
            "pct_blank_meth": round(100 * sub[sub.meth == "(blank)"].n.sum() / n, 2),
            "pct_other_meth": round(100 * sub[sub.meth == "other"].n.sum() / n, 2),
        })
    q = pd.DataFrame(q)
    print(q.to_string(index=False))
    out["5_data_quality"] = q

    # -------------------------------------------------------------- 1 ----
    section("1. WHAT IS THE PERCENTAGE A PERCENT OF?  (rows reported as a percentage or algorithm, i.e. not dollar-only)")
    form = df[df.vt.str.contains("P|A")].copy()
    form["basis"] = form.apply(basis, axis=1)
    b = shares(form, ["hospital"], "basis").reindex(order)
    b["formula_rows"] = form.groupby("hospital").n.sum().reindex(order)
    print(pct(b.drop(columns="formula_rows")).assign(formula_rows=b.formula_rows).to_string())
    print("\nhospital-weighted, by group:")
    print(pct(hospital_weighted(form, "group", "basis")).to_string())
    out["1_formula_basis_by_hospital"] = b

    print("\n'fee schedule' rows (any valtype): what fee schedule? (text flags)")
    fs = df[df.meth == "fee schedule"].copy()
    fs["fs_basis"] = fs.apply(lambda r: "names Medicare" if r["med"] else
                              ("APC/DRG grouper" if r["grp"] else "unstated"), axis=1)
    print(pct(shares(fs, ["hospital"], "fs_basis").reindex(order)).to_string())

    print("\nhow many formula rows ALSO carry a lesser-of-charges / stop-loss clause:")
    print(pct(form.groupby("hospital").apply(lambda x: x[x.les].n.sum() / x.n.sum())
              .reindex(order)).to_string())

    print("\nmost common algorithm/notes text per hospital for formula methodologies (digits -> #):")
    for name in order:
        _, s = states[name]
        print(f"\n  [{name}]")
        for m in ("percent of total billed charges", "other", "fee schedule", "case rate", "per diem"):
            c = s["notes"].get(m)
            if not c:
                continue
            tops = [(t, n) for t, n in c.most_common(40) if t.strip(" |")][:2]
            for t, n in tops:
                print(f"    {m[:14]:<14} {n:>9,}  {t[:150]}")

    # -------------------------------------------------------------- 2 ----
    section("2. METHODOLOGY MIX - big systems vs small (all payer rows)")
    print("per hospital:")
    m = shares(df, ["hospital"], "meth").reindex(order)
    print(pct(m).to_string())
    print("\npooled by group (big files dominate):")
    print(pct(shares(df, ["group"], "meth")).to_string())
    print("\nhospital-weighted by group (each hospital counts once):")
    print(pct(hospital_weighted(df, "group", "meth")).to_string())
    out["2_methodology_by_hospital"] = m

    print("\nhow rates are REPORTED (valtype: D=dollar P=percentage A=algorithm), per hospital:")
    v = shares(df, ["hospital"], "vt").reindex(order)
    print(pct(v).to_string())
    out["2_valtype_by_hospital"] = v

    # -------------------------------------------------------------- 3 ----
    section("3. REPORTING vs REAL CONTRACT - dollar rows whose methodology/notes say percent-of-charges")
    d = df[df.vt.str.contains("D")]
    r = []
    for name in order:
        sub = d[d.hospital == name]
        n = sub.n.sum()
        poc = sub[sub.meth == "percent of total billed charges"].n.sum()
        poc_text = sub[sub.chg & ~sub.les].n.sum()
        est = sub[sub.est].n.sum()
        dp = sub[sub.vt.isin(["DP", "DPA"])].n.sum()
        r.append({"hospital": name, "group": sub.group.iat[0], "dollar_rows": n,
                  "pct_meth_poc": round(100 * poc / n, 2),
                  "pct_dollar_AND_pct_filled": round(100 * dp / n, 2),
                  "pct_notes_say_billed_charges": round(100 * poc_text / n, 2),
                  "pct_notes_say_estimated": round(100 * est / n, 2),
                  "pct_meth_fee_sched": round(100 * sub[sub.meth == "fee schedule"].n.sum() / n, 2),
                  "pct_meth_case_perdiem": round(100 * sub[sub.meth.isin(["case rate", "per diem"])].n.sum() / n, 2)})
    r = pd.DataFrame(r)
    print(r.to_string(index=False))
    print("\nNo file has a separate estimated_amount column (v3.0.0 template); 'estimated' is searched in notes/algorithm text.")
    for name in order:
        cols = states[name][1]["meta"].get("columns")
        if cols and any("estimat" in c for c in cols):
            print("  !! estimated column present in", name)
    out["3_dollar_rows"] = r

    # -------------------------------------------------------------- 4 ----
    section("4. LIKE WITH LIKE")
    code_sets = {}
    crec = []
    for name in order:
        _, s = states[name]
        code_sets[name] = {(k[0], k[1]) for k in s["code"]}
        for (ct, code, setting, meth, vt), n in s["code"].items():
            crec.append((name, ct, code, setting, canon_meth(meth), vt, n))
    common = set.intersection(*code_sets.values())
    cdf = pd.DataFrame(crec, columns=["hospital", "ct", "code", "setting", "meth", "vt", "n"])
    cdf["group"] = cdf.hospital.map(lambda h: "big" if states[h][0][2] >= BIG_CUTOFF else "small")
    cc = cdf[[(a, b) in common for a, b in zip(cdf.ct, cdf.code)]]
    print(f"codes (CPT/MS-DRG) with payer rows at all {len(order)} hospitals: "
          f"{len(common)}  (CPT {sum(1 for t, _ in common if t == 'CPT')}, "
          f"MS-DRG {sum(1 for t, _ in common if t == 'MS-DRG')})")
    print("\ncommon codes only - methodology per hospital:")
    cm = shares(cc, ["hospital"], "meth").reindex(order)
    print(pct(cm).to_string())
    print("\ncommon codes only - hospital-weighted by group x setting:")
    for st in ("inpatient", "outpatient", "both"):
        sub = cc[cc.setting == st]
        if sub.empty:
            continue
        print(f"\n  setting = {st}  ({sub.hospital.nunique()} hospitals use it)")
        print(pct(hospital_weighted(sub, "group", "meth")).to_string())
    print("\ncommon MS-DRGs only (inpatient by definition), per hospital:")
    ccd = cc[cc.ct == "MS-DRG"]
    print(pct(shares(ccd, ["hospital"], "meth").reindex(order)).to_string())
    out["4_common_codes_by_hospital"] = cm

    print("\nsetting split of ALL payer rows, per hospital (shows who uses 'both'):")
    print(pct(shares(df, ["hospital"], "setting").reindex(order)).to_string())

    print("\nWITHIN INSURER - rows with a CPT/MS-DRG code, share percent-of-charges / fee schedule / case+per diem / other:")
    prec = []
    for name in order:
        _, s = states[name]
        for (payer, setting, bucket, hc, meth, vt), n in s["payer"].items():
            if not hc:
                continue
            prec.append((name, payer_family(payer), canon_meth(meth), n))
    pdf = pd.DataFrame(prec, columns=["hospital", "family", "meth", "n"])
    pdf["meth"] = pdf.meth.replace({"case rate": "case/per diem", "per diem": "case/per diem"})
    for fam in [f for f, _ in PAYER_FAMILIES]:
        sub = pdf[pdf.family == fam]
        if sub.hospital.nunique() < 4:
            continue
        t = pct(shares(sub, ["hospital"], "meth")).reindex([h for h in order if h in set(sub.hospital)])
        t["rows"] = sub.groupby("hospital").n.sum()
        print(f"\n  [{fam}]")
        print(t.to_string())
    out["4_within_payer"] = pdf.groupby(["family", "hospital", "meth"]).n.sum().reset_index()

    for k, v in out.items():
        v.to_csv(os.path.join(IN_DIR, f"{k}.csv"))


if __name__ == "__main__":
    main()
