# How Knowable Are Hospital Prices? A Dallas-Fort Worth Case Study

**Summary.** I pulled and analyzed the price-transparency files of 12 hospitals across Dallas-Fort Worth to measure how much of each hospital's pricing is a flat dollar amount versus a percentage or formula.

**Initial analysis** suggested that large systems negotiate almost everything as flat dollar rates. HCA's files looked 99.996% flat-dollar, while the public hospitals were about 8% formula-based. The share was nearly identical within each chain and lined up closely with system size. My working explanation was bargaining power: big chains can demand flat rates and small hospitals can't. Parts 1–7 below are that original analysis, kept as written.

**A follow-up check of the methodology field** (`standard_charge|methodology`, the column that says what each rate is based on) showed that this explanation was wrong. The two sets of numbers measure different things. Parts 1–7 measured how each rate shows up in the file: whether a row carries the actual-paid fields, which I used as a stand-in for "formula-based." The follow-up reads the methodology column, which says what the contract is based on. The two can disagree. For example, Parkland is ~92% flat-dollar by the first measure, but 86% of its rows are labeled percent of charges, mostly shown as a dollar amount next to the percentage.

In the comparisons below, **large systems** are HCA (Medical City Dallas, Fort Worth, Plano), Baylor Scott & White (Baylor University Medical Center) and Texas Health Resources (Presbyterian Dallas and Plano), each with more than 4,000 beds systemwide. **Smaller systems and standalone hospitals** are Methodist (Dallas and Charlton), UT Southwestern, JPS, Parkland and Huguley, each with 1,800 or fewer. Size here means the contracting system, not the hospital; Parkland, for example, is a large hospital that isn't part of a multi-hospital chain.

What the follow-up found:

- **Large systems' files look mostly flat-dollar, but many of those rows are percent-of-charges contracts converted to dollars.** About half of HCA's rows (50–59%) and 82% of Baylor's are labeled "percent of total billed charges" yet appear as dollar amounts. Much of the original gap reflects how systems fill in the file, not what they negotiated.
- **Underneath, large systems actually use more percent-of-charges contracts than smaller systems and standalone hospitals:** 55% of rows vs 41%, each hospital weighted equally. This also holds on the 2,595 billing codes that all 12 hospitals list.
- **The pattern depends more on the insurer–hospital pair than on size.** The same insurer can be mostly flat-rate at one hospital and mostly percent-of-charges at another, and two public safety-net hospitals (Parkland and JPS) sit at opposite extremes.
- **The original coverage metric partly measured how hospitals fill in the file, not contract type.** Part 7 lists "I'm assuming perfect compliance, and I never checked it" as a limit. The follow-up is effectively that check. HCA reports percent-of-charges contracts as dollar amounts and leaves the actual-paid fields blank, so in the original numbers those rows look like flat-rate deals.

**Caveats:** 12 hospitals in one metro area; one snapshot of files (Feb–May 2026); for some hospitals, what a rate is based on (billed charges vs. Medicare) was read from free-text notes, so those labels are approximate. Full tables and details are in [methodology_findings.md](methodology_findings.md).

## Part 1: The Setup

Since 2021, U.S. hospitals have been required to publicly post a complete list of their prices in a specific machine-readable format (a rule enforced under 45 CFR 180.50). These files list, for every service the hospital bills, what each insurance company has agreed to pay.

There are two fundamentally different kinds of prices in these files:

1. **Real numbers.** A flat dollar amount, like "Aetna pays $1,275 for a knee replacement." Simple, knowable in advance.
2. **Mystery formulas.** A percentage or algorithm instead of a number, like "Aetna pays 44% of whatever we bill." The hospital can't tell a patient (or a researcher) the actual dollar figure in advance, because it depends on the bill, which depends on the visit.

Starting in 2026, CMS added a new requirement for the mystery-formula rows: hospitals must also disclose what that formula *actually paid out*, historically: a median amount, a 10th/90th percentile, and how many real claims that's based on. This data comes from actual remittances (real insurance payments), not estimates, and CMS requires it be filled in for every formula-based row.

That last detail matters for how to read this whole report. Because hospitals are *required* to fill in the actual-paid fields for every formula row, the fraction of a hospital's price list carrying that data is, in practice, just a measurement of **how much of that hospital's pricing is formula-based in the first place**, rather than flat-rate. This project's real question turned out to be simpler than it first sounds: **what fraction of a hospital's prices are "give us a real number" deals versus "trust our formula" deals, and why does that fraction vary so much from one hospital to the next?**

Where this is written, for more info:
- [CMS fact sheet on hospital price transparency](https://www.cms.gov/files/document/mln7215754-hospital-price-transparency.pdf) — the plain-language summary of the rule.
- [45 CFR Part 180, Subpart C](https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-D/part-180) — the actual binding regulation defining what goes into a hospital's machine-readable file, including the 2026 actual-paid disclosure requirement.

## Part 2: What I Did

I pulled and analyzed **12 hospitals** across the Dallas-Fort Worth metro area:

- **HCA / Medical City**: Dallas, Fort Worth, Plano (3 facilities, one corporate chain)
- **Baylor Scott & White**: Baylor University Medical Center
- **Methodist Health System**: Methodist Dallas, Methodist Charlton (2 facilities, one chain)
- **Texas Health Resources**: Presbyterian Dallas, Presbyterian Plano, and Texas Health Huguley (a joint venture, not fully owned by THR)
- **UT Southwestern**: an academic medical center
- **JPS Health Network**: Tarrant County's public safety-net hospital
- **Parkland Health**: Dallas County's public safety-net hospital

**Finding the files.** Mostly, I found these by going directly to each hospital's own website and locating its official "pricing transparency" page, then pulling the direct machine-readable-file link from there. (There is reportedly a standardized `cms-hpt.txt`-style discovery path some tooling uses to crawl for these files automatically. I did not use or test it in this project; every file here was located by hand, hospital by hospital.)

**Reading the files without choking on them.** These files are too large to open normally: several exceed a gigabyte, one hit 2.2GB. I built a small pipeline that streams each file record by record (never holding more than one chunk in memory at a time), so a 2GB file processes in under 40 seconds instead of crashing a laptop.

**Counting what was in them.** For every priced service in every file, I recorded:
- Whether it's billed under a flat dollar amount, or a formula
- If it's a formula, whether the new 2026 "actual paid" fields are filled in
- What *kind* of service it is: specifically, whether the billing code represents an actual clinical procedure (a doctor visit, a scan, a surgery) or a physical supply item (a screw, an implant, a drug). This distinction turned out to matter a great deal; see Part 6.

I call the resulting percentage, the share of a hospital's price rows billed as a formula deal (which, given the CMS requirement, is essentially the same as "carries real actual-paid data"), its **coverage**. A hospital with low coverage negotiates almost everything as a flat dollar rate; a hospital with high coverage has a much larger share of its contracts locked into "trust the formula" arrangements.

## Part 3: What I Found

> **Note:** the follow-up analysis changes how this section should be read. See the [summary](#how-knowable-are-hospital-prices-a-dallas-fort-worth-case-study) at the top.

The headline result: **every hospital chain has its own number, and it's remarkably consistent within the chain, but wildly different between chains.**

| Hospital | Chain | Procedure-code coverage |
|---|---|---|
| Medical City Fort Worth | HCA | 0.0037% |
| Medical City Plano | HCA | 0.0032% |
| Medical City Dallas | HCA | 0.0058% |
| Baylor University Medical Center | Baylor Scott & White | 0.0053% |
| Texas Health Presbyterian Dallas | Texas Health Resources | 0.4919% |
| Texas Health Presbyterian Plano | Texas Health Resources | 0.5190% |
| UT Southwestern | Academic | 0.7096% |
| Methodist Charlton | Methodist Health System | 1.3020% |
| Methodist Dallas | Methodist Health System | 1.6709% |
| Texas Health Huguley | Joint venture (single hospital) | 4.9917% |
| JPS Health Network | Public, Tarrant County | 7.7343% |
| Parkland Health | Public, Dallas County | 8.2754% |

Two patterns jump out:

- **Same chain, different city, almost identical.** HCA's three Dallas-area hospitals all land within a hair of 0.004%, despite being different buildings, different neighborhoods, different patients. Same story for Methodist's two hospitals (1.30% and 1.67%) and Texas Health Resources' two Presbyterian hospitals (0.49% and 0.52%).
- **Different chain, wildly different, up to about 2,000x apart.** Parkland's 8.28% coverage is roughly 2,000 times HCA's average of 0.004% (and as much as ~2,600x against HCA's single lowest facility). That's not two similar numbers with some noise. That's two entirely different contracting environments, sitting twenty miles apart in the same metro area.

Worth keeping in view while reading the rest of this: even Parkland, the most formula-heavy hospital I looked at, is still ~92% flat-dollar. The variation above is real and large in *relative* terms, but it's variation within a small tail of each hospital's price list, not evidence that most hospital pricing is unknowable.

The natural conclusion: whatever determines this number, it isn't the *hospital*. It's the *contract*, negotiated once by a corporate office and applied everywhere that office's name appears.

## Part 4: What I Tested and Ruled Out

I had three competing explanations along the way. Here's how each one died.

**Was it the software?** Different hospitals use different systems to generate these files: different file formats, different column layouts, different hosting providers. Maybe the number was really measuring which software vendor a hospital used, not anything about the hospital itself. I checked encoding, column ordering, and hosting domain for every file. One hospital (UT Southwestern) really did use different software from a third-party vendor than everyone else. But then JPS and Parkland, both self-hosted, both using the plainest, simplest file format in the entire dataset, turned in the two *highest* numbers of all twelve hospitals. If software were driving this, the plainest files should have looked like everyone else's. They didn't. **Ruled out.**

**Was it for-profit vs. nonprofit?** HCA is for-profit; most of the rest are nonprofit. Maybe ownership type explains it. It doesn't: HCA (for-profit) and Baylor (nonprofit) landed at nearly the same rock-bottom number. Methodist (nonprofit) landed roughly 315x higher than Baylor (also nonprofit). UT Southwestern, an academic center, sat in the *middle* of the pack, not at either extreme. There's no clean for-profit/nonprofit line anywhere in this data. **Ruled out.**

**Was it patient mix, rich vs. poor?** This was my best-looking theory for a while. The idea: hospitals that see more Medicaid and low-income patients might have contracts that are more often formula-based rather than flat-rate, so they'd show higher coverage. With the first 5-6 hospitals, this looked *great*: a strong, clean relationship between a hospital's share of Medicaid/public-program patients and its coverage number. Then I added the other 6 hospitals. The relationship fell apart, from a promising 0.87 correlation down to essentially nothing (0.14) once measured properly. The hospital that killed it: Texas Health Huguley, which has the *lowest* public-patient share of any hospital in the dataset, yet the third-*highest* coverage number. **Ruled out**, or at least, not supported by this data.

## Part 5: My Best Guess

> **Note:** the follow-up analysis did not support this explanation: large systems turned out to use *more* percent-of-charges contracts, not fewer. See the [summary](#how-knowable-are-hospital-prices-a-dallas-fort-worth-case-study) at the top.

**Bargaining power.** A giant hospital chain (HCA operates 190 hospitals nationally) can tell an insurance company: give us a straightforward, real price, or we walk away from the table entirely. A single small hospital, or a joint-venture facility that doesn't share in a bigger chain's leverage, can't make that threat. It has to take whatever arrangement it's offered, which more often means a formula deal instead of a flat rate. Under this reading, a *high* coverage number isn't a sign of anything virtuous about a hospital. It's a sign the hospital couldn't get a straight answer out of its insurers.

I tested this using each hospital system's total number of licensed beds (a standard proxy for market/negotiating power) against its coverage number. The result was striking: **a correlation of -0.93** across the 7 truly independent contracting entities in my data. Bigger systems, dramatically lower coverage.

![Beds vs. coverage, log-log scatter, showing a strong downward trend](beds_vs_coverage.png)

Under this theory, Huguley (the hospital that broke the "rich vs. poor" story) makes perfect sense: it's the single smallest negotiating unit in the whole dataset, a lone joint-venture hospital with none of a big chain's leverage, and it shows one of the highest formula-deal shares of any hospital I looked at.

**I want to be completely clear about what this is and isn't.** This is a hunch that happened to fit the same 12 hospitals I'd already been staring at, not a hypothesis tested on new data. It needs to be tested against hospitals I have not yet looked at before anyone, including me, should believe it.

## Part 6: My Mistakes

I'm including this section because it's the most honest part of the project, and because each mistake taught me something I'd have otherwise reported wrong.

**The screws.** My first read of UT Southwestern's file showed an eye-catching number, far higher coverage than any other hospital. Before writing that up as a finding, I asked a simple question: is this spread across the hospital's whole price list, or hiding in one place? It was hiding in one place. Nearly half of that entire number came from a single billing code: a generic orthopedic screw. Hospitals stock dozens of physical screw products from different manufacturers that all bill under the same generic code, and each one generates its own full set of insurance-company rows. Once I separated "actual medical procedures" from "physical supplies and devices" and looked at procedures only, UT Southwestern's headline number dropped from 3.13% to roughly a tenth of that. The lesson I now apply everywhere in this project: never trust a percentage without checking whether it's spread out or concentrated in one place.

**The bug where dollar prices looked like procedure codes.** My code-matching logic searched each row of text for target billing codes, using a rule that a code had to be bordered by something that wasn't a letter or number, so "470" (a real code) wouldn't accidentally match inside "4701." The problem: a decimal point *also* counts as "not a letter or number." A dollar figure like $470.82 satisfied the exact same rule as the actual billing code 470. This wasn't cosmetic: it inflated my "rows matched" count by about 90% at two different hospitals, and it made one specific procedure code look like it existed at hospitals where it actually didn't. I fixed it by only matching inside the file's real code columns, never against the row as raw text.

**The patient-counting error that broke my best number.** When I built the "how many of a hospital's patients are on Medicaid/public programs" measurement, the number underlying my "rich vs. poor" theory, I used a simple keyword search: does the plan name say "Medicaid" or "Medicare"? Most hospitals spell it out. HCA doesn't: it abbreviates Medicare as "MCR" or "MGMCR" in its files. My keyword search missed every single one. That meant roughly two-thirds of HCA's patient records landed in an "unclassified" bucket, and HCA's true public-patient share was understated by about half. HCA made up 3 of my original 9 hospitals, sitting at one end of the relationship I was measuring, so this wasn't a small error tucked in a footnote. It was directly inflating the very correlation I was about to report as a finding. I only caught it by manually checking all ~140 unique payer names in HCA's file by hand. I also want to flag, plainly: I initially reported that correlation with a p-value, as though it were statistically confirmed. It wasn't a valid test: I built the theory by looking at this data, then "tested" it on the same data. That's not confirmation. I've dropped the p-value and describe every correlation in this project as descriptive, not proof.

## Part 7: Limits

- **12 hospitals, one metro area.** Everything here is Dallas-Fort Worth. I have no idea whether any of this holds in another city.
- **Only 7 truly independent decision-makers.** Three "Medical City" hospitals share one negotiating team; two "Methodist" hospitals share another; two "Texas Health Presbyterian" hospitals share another. Treated honestly, I don't have 12 independent data points. I have 7.
- **Some of my ideas were formed by looking at the data first, then tested on the same data**: both the "rich vs. poor" theory and the "bargaining power" theory. Neither should be treated as confirmed until tested on hospitals outside this original set.
- **Some of my measurements are themselves approximate.** Bed counts (my bargaining-power proxy) are solidly sourced for the big chains but rougher for Methodist and Huguley. My "public-patient share" classifier was hand-corrected for HCA specifically, after I caught the abbreviation problem; it's possible similar, smaller undercounts remain in the other hospitals' numbers.
- **Rare codes are noisy.** One of my tracked procedures (a cardiac stent DRG) showed up at only a handful of hospitals. That could mean something about pricing transparency, or it could just mean it's a low-volume procedure. CMS itself flags low-count figures as statistically unreliable, and I can't fully rule that out here.
- **I'm assuming perfect compliance, and I never checked it.** Coverage measures formula-based rows that carry the required actual-paid data. A hospital with formula deals that omitted those fields would be indistinguishable, in my numbers, from a hospital with no formula deals at all. I did not independently verify compliance for any hospital in this dataset.
  - *Update, Dec 2026:* the follow-up analysis checked this. Hospitals such as HCA report percent-of-charges contracts as dollar amounts with no actual-paid data. The limit is real, and it explains much of the gap in Part 3.

## How to Run This

The pipeline is seven small Python scripts plus two shared modules (`code_classify.py`, `mrf_io.py`), run in order against a raw file in `data/raw/`:

1. `step1_inspect.py <file>`: finds the header row (CSV) or the charge-records array key (JSON); tells you what to pass to everything else.
2. `step2_filter.py <file> --skiprows N` (or `--array-key KEY`): pulls out rows matching the target procedure codes, tagged as device/procedure/other; writes to `data/extract/`.
3. `step3_coverage.py <file> ...`: the headline metric, file-wide coverage split by device/procedure/other, logged to `data/extract/coverage_report.csv`.
4. `step4_payer_breakdown.py <file> ...`: breaks the formula-deal rows down by payer, for checking a specific mechanism (e.g. "is this just Medicaid?").
5. `step5_payer_mix.py <file> ...`: each hospital's overall payer mix (Medicaid/Medicare Advantage/ACA Exchange/commercial share), logged to `data/extract/payer_mix_report.csv`.
6. `step6_methodology.py <file> ...`: tags every payer row by contract methodology, how the rate is reported (dollar / percentage / algorithm), and what the notes say it is based on; saves aggregated counts to `data/extract/methodology/`.
7. `step7_methodology_report.py`: no arguments; reads all of step 6's output and prints the follow-up tables (methodology mix, reporting vs contract, common codes, within-insurer), also saved as CSVs in `data/extract/methodology/`.

## Update, Dec 2026: Follow-up Analysis

The summary at the top now reflects a follow-up analysis of the contract methodology column; Parts 1–7 are kept as originally written. Full tables, definitions and caveats are in [methodology_findings.md](methodology_findings.md).
