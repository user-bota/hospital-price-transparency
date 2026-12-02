# Methodology checks: is the size difference about contracts or about how files are filled in?

These notes come from `step6_methodology.py`, which streams every raw file and saves counts to `data/extract/methodology/*.pkl`, and `step7_methodology_report.py`, which prints the tables and writes them as CSVs to the same folder. The unit is one payer row, about 42.5M rows across 12 hospitals.

Groups: **big** = HCA (3), Baylor Scott & White, Texas Health Resources (2), each with more than 4,000 system beds. **small** = Methodist (2), UT Southwestern, JPS, Parkland and Huguley, each with 1,800 beds or fewer. The cut falls at the largest gap in the bed counts. Every group share below is **hospital-weighted** (each hospital counts once) unless it says "pooled."

## Headline

**The size gap in "coverage" comes mostly from how files are filled in, not from the contracts.** About half of HCA's rows are labeled `percent of total billed charges` in the methodology column. They still appear in the file as dollars: 99.4% of HCA rows are dollar-only, with notes reading "reimbursement will be X% of billable gross charges." Baylor's rows are 82% percent-of-charges by methodology. On the contracts themselves, big systems are *not* less percent-of-charges than small ones. They are slightly *more*: 55% vs 41% of rows. What differs is that HCA and Baylor turn those percentages into dollars and leave the actual-paid fields blank. The README's "HCA is 99.996% flat-dollar" describes how the file was filled in, not how the contracts work.

## 1. What is the percentage a percent of?

Rows reported as a percentage or algorithm, classified from the methodology column plus algorithm and notes text. Stop-loss, outlier and lesser-of-charges clauses are removed before the text is tested for "charges."

| | % of charges | % of Medicare | DRG/APC/case/per diem | mixed | unstated |
|---|---|---|---|---|---|
| big | 81.9 | 0.0 | 11.5 | 1.7 | 4.9 |
| small | 55.1 | 4.4 | 17.0 | 18.2 | 5.3 |

- **For small hospitals the percentages are overwhelmingly percent of charges, not percent of Medicare.** Parkland is 94% percent of charges and Methodist 73–82%. Explicit "% of Medicare" shows up only at Methodist (9–15%) and JPS (2.5%).
- The rest is mostly DRG/APC-based. JPS and Huguley write MS-DRG base rates, case rates and per diems, plus percent-of-billed-charges carve-outs for burn, trauma and similar cases. UTSW's "other" rows say "reimbursement bundled into DRG/APC rate," meaning no separate payment, not a formula.
- Text for "fee schedule" rows almost never names the schedule. The exceptions are Methodist (61–77% name Medicare, e.g. "200% of FSC: XR OPPS LAB FSC"), JPS (54% cite APC or MS-DRG) and Baylor (8%). Everywhere else the base is unstated, so "fee schedule" cannot be read as "percent of Medicare" without more information.

## 2. Methodology mix, big vs small (all payer rows)

| | % of charges | fee schedule | case rate | per diem | other |
|---|---|---|---|---|---|
| big (hospital-weighted) | 55.3 | 16.8 | 9.0 | 1.6 | 17.3 |
| small (hospital-weighted) | 40.7 | 39.3 | 0.5 | 0.1 | 19.4 |
| big (pooled) | 50.8 | 14.5 | 8.6 | 1.5 | 24.5 |
| small (pooled) | 48.8 | 15.5 | 0.9 | 0.0 | 34.8 |

Big systems do have more case-rate and per-diem contracts (about 10% vs about 1%). They do **not** have fewer percent-of-charges contracts. Small hospitals lean toward "fee schedule," but almost all of that is JPS (75%) and Huguley (95%).

How rates are *reported* differs far more than the contracts. HCA, Baylor, JPS and Huguley are 75–99% dollar-only. THR, UTSW, Methodist and Parkland put a percentage next to the dollar on 33–85% of rows.

## 3. Reporting vs real contract

Dollar-valued rows where the methodology is `percent of total billed charges`:

| Hospital | dollar rows labeled % of charges | percentage also filled | notes say "estimated" |
|---|---|---|---|
| MC Dallas / Fort Worth / Plano | 50 / 59 / 51% | 0% | 0% |
| Baylor UMC | 82% | 0% | 0% |
| THR Dallas / Plano | 91 / 91% | 91 / 91% | 0% |
| Methodist Dallas / Charlton | 67 / 54% | 67 / 54% | 100% |
| UT Southwestern | 73% | 73% | 0% |
| Parkland | 86% | 86% | 0% |
| JPS, Huguley | 0% | 0% | 0% |

- At every hospital except JPS and Huguley, most dollar figures are percent-of-charges contracts turned into dollars.
- **No file has an `estimated_amount` column**: all are on CMS template v3.0.0, which replaced it with median and percentiles. Methodist writes "Estimated Allowed Amount: …" in the notes on every dollar row instead.
- HCA and Baylor drop the percentage entirely, and THR, UTSW and Parkland keep it, which is why the old coverage metric separates these hospitals so sharply.

## 4. Like with like

**Common codes:** 2,595 codes have payer rows at all 12 hospitals (1,969 CPT and 626 MS-DRG). Numeric HCPCS Level I codes are counted as CPT, because some files label CPT codes as HCPCS.

| setting (common codes) | % of charges | fee schedule | case rate | per diem | other |
|---|---|---|---|---|---|
| inpatient, big | 19.2 | 31.4 | 9.6 | 16.4 | 23.4 |
| inpatient, small | 11.9 | 21.8 | 4.8 | 0.1 | 61.4 |
| outpatient, big | 37.1 | 40.5 | 20.1 | 0.0 | 2.2 |
| outpatient, small | 18.2 | 78.1 | 1.0 | 0.0 | 2.7 |

- With the same codes compared, big systems are **more** percent-of-charges than small ones in both settings. That cuts against the bargaining-power story.
- MS-DRGs are priced prospectively almost everywhere. Only the label differs: case rate at Baylor, THR and UTSW (95–99%); fee schedule plus per diem at HCA; "other" (DRG weight × base) at Methodist. **Parkland is the one hospital with substantial percent-of-charges on inpatient DRGs (46%).**
- Methodist (93–95%) and Parkland (86%) label most rows `setting = both`, so the inpatient/outpatient split is weak for those three hospitals.

**Within insurer** (rows with a CPT or MS-DRG code): methodology varies by insurer–hospital pair, not by hospital size. Examples:
- Cigna: HCA 83–85% case/per diem, Baylor 69% percent of charges, Parkland 100% percent of charges.
- BCBS: HCA 97% fee schedule, Huguley 98% fee schedule, Parkland 82% percent of charges.
- UnitedHealthcare: MC Dallas 99.5% percent of charges, Huguley 95% fee schedule.

The steady pattern is that Parkland is percent-of-charges-heavy with almost every insurer (46–100%), while JPS and Huguley almost never are. Both are public safety-net hospitals in the smaller-system group (Parkland is a large hospital, but not part of a multi-hospital system), which argues against size as the driver.

## 5. Data quality

- **Row counts are very uneven.** THR's two hospitals make up 37% of all pooled rows, HCA's three 37% and UTSW 13%. JPS and Huguley together are 0.5%. Pooled and hospital-weighted shares differ noticeably (small "fee schedule": 15.5% pooled vs 39.3% weighted), so only weighted shares should be reported.
- **Dates and template:** all 12 files are CMS v3.0.0, last updated between 2026-02-18 and 2026-05-29. No mixed formats. Baylor's disclaimer says its rates are "effective as of the last refresh of this file (6/13/25)," so its contract data may be about 8 months older than its file date.
- **Blank methodology:** essentially none (0.34% at JPS, under 0.01% elsewhere).
- **"other" methodology is large in some files:** THR 49–55%, UTSW 51%, Methodist 13–20%, JPS 23%. At THR and UTSW it is mostly packaged services ("bundled into MS-DRG/APC payment where appropriate"), which are rows with no separate price, not formula contracts. Those rows should be excluded or flagged before any count of "formula" rows.

## What this means for the README

- Part 5's bargaining-power reading (bigger systems get flat rates) is not supported once the methodology column is read. HCA and Baylor have as many percent-of-charges contracts as anyone. They report them as dollars without actual-paid data.
- Coverage, measured as `median_amount` present, tracks a file-filling convention: whether a percent-of-charges row is written as dollar + percentage + median, or as a computed dollar alone. This also bears on the README's "assuming perfect compliance" limit. HCA's rows are formula contracts that carry no actual-paid data, which is the case that limit warned would be invisible.
- One caveat on the text classification: it uses regex over free-text notes, and some vendors (HCA, THR) put little in the notes. Their "% of charges" share comes from the methodology column alone.
