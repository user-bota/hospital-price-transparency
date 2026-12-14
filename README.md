# How Knowable Are Hospital Prices? A Dallas-Fort Worth Case Study

I analyzed the price-transparency files of 12 Dallas-Fort Worth hospitals to see how much of their pricing is a flat dollar amount and how much is a percentage or formula. Large systems' files look almost entirely flat-dollar. Their contracts aren't: the difference is mostly in how each hospital fills in its file.

## The question

Since 2021, U.S. hospitals must post machine-readable files listing what each insurer pays for each service ([CMS fact sheet](https://www.cms.gov/files/document/mln7215754-hospital-price-transparency.pdf), [45 CFR 180](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-D/part-180)). Some rates are flat dollar amounts, which a patient can know in advance. Others are formulas, such as "60% of billed charges," which a patient can't. **How much of each hospital's pricing is formula-based, and why does that vary so much between hospitals?**

## What I found

1. **The big gap between hospitals is mostly a reporting difference.** HCA's files look 99.996% flat-dollar, but about half of HCA's rows (50–59%) and 82% of Baylor's are labeled "percent of total billed charges" in the methodology column. They show up as dollar amounts because those hospitals convert the percentage to dollars and leave the percentage field blank.
2. **Large systems actually use more percent-of-charges contracts, not fewer:** 55% of rows vs 41% for smaller systems, with each hospital weighted equally. This also holds on the 2,595 billing codes that all 12 hospitals list.
3. **Contract type depends more on the insurer–hospital pair than on system size.** The same insurer can be mostly flat-rate at one hospital and mostly percent-of-charges at another. Two public safety-net hospitals, Parkland and JPS, sit at opposite extremes.

| | Contracts labeled percent of charges | Rows that show a percentage in the file |
|---|---|---|
| Large systems (HCA ×3, Baylor, THR ×2) | 55% | 15% |
| Smaller and standalone (Methodist ×2, UTSW, Parkland, JPS, Huguley) | 41% | 41% |

![Per hospital: share of rows labeled percent of charges vs share that show a percentage in the file](label_vs_reporting.png)

At smaller hospitals the two measures match. At HCA and Baylor they don't, and that gap is what made the large systems look flat-dollar.

## How my answer changed

My first analysis measured how rates appear in the file, and found that large systems looked almost entirely flat-dollar. The share lined up closely with system size (ρ = −0.93 against total beds), so I explained it as bargaining power: big chains can demand flat rates. A follow-up check of the `standard_charge|methodology` column showed this was wrong. Large systems have as many percent-of-charges contracts as anyone. HCA and Baylor just report them as dollars without the actual-paid data. The original write-up, including the mistakes I caught along the way, is in [original_analysis.md](original_analysis.md).

## Data and approach

- **12 hospitals** in 7 contracting systems: HCA/Medical City (3), Baylor Scott & White, Texas Health Resources (2), Methodist (2), UT Southwestern, JPS, Parkland, and Texas Health Huguley. "Large" means a system with more than 4,000 beds systemwide.
- **About 42.5M payer rows** from files published Feb–May 2026, all on CMS template v3.0.0. Each file was found by hand on the hospital's own website.
- **Streaming pipeline:** files reach 2.2 GB, so each one is read record by record and never loaded into memory whole.
- **Methodology column:** each row is tagged by its contract methodology (percent of charges, fee schedule, case rate, per diem, other) and by how the rate is reported (dollar, percentage, algorithm, or a combination).
- Group shares weight each hospital equally, because row counts are very uneven (THR alone is 37% of all rows). Full tables, definitions and checks are in [methodology_findings.md](methodology_findings.md).

## Limits

- **One metro area, 12 hospitals, and only 7 independent contracting systems.** None of this has been tested elsewhere.
- **One snapshot.** Baylor's file says its rates date from June 2025, about 8 months before the file date.
- **Some labels are approximate.** What a percentage is a percent of (charges vs Medicare) was partly read from free-text notes, and some vendors write very little there.
- **"Other" methodology is large at THR and UTSW (about 50%),** mostly packaged services with no separate price. These rows should be flagged before any count of "formula" rows.

## How to run

Scripts run in order against a raw file in `data/raw/` (raw files are not in the repo). Shared helpers are in `code_classify.py` and `mrf_io.py`.

1. `step1_inspect.py <file>`: finds the CSV header row or the JSON array key to pass to the other scripts.
2. `step2_filter.py <file> --skiprows N` (or `--array-key KEY`): extracts rows for the target codes into `data/extract/`.
3. `step3_coverage.py <file> ...`: the original coverage metric → `data/extract/coverage_report.csv`.
4. `step4_payer_breakdown.py <file> ...`: formula rows broken down by payer.
5. `step5_payer_mix.py <file> ...`: each hospital's payer mix → `data/extract/payer_mix_report.csv`.
6. `step6_methodology.py <file> ...`: tags every payer row by methodology and reporting type → `data/extract/methodology/`.
7. `step7_methodology_report.py`: no arguments. Prints the follow-up tables and saves them as CSVs.

Charts: `make_methodology_chart.py` (this page, reads step 7's CSVs) and `make_chart.py` (the beds vs coverage chart in the original analysis).
