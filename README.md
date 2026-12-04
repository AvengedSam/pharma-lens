# Pharma Lens

A data platform on free public drug data. It joins US drug spending (Medicare Part D and Medicaid), drug safety signals from FDA adverse event reports, and an India lens (essential medicines, ceiling prices, Jan Aushadhi sales and pharma production) on one standard drug key from RxNorm. The pipeline ends in 15 small Parquet files. A Power BI report and a live web page both read them.

Not medical advice. A safety signal means a side effect is reported unusually often with a drug. It doesn't prove the drug caused it.

## What you can open

- **Live page** ([pharma-lens-psi.vercel.app](https://pharma-lens-psi.vercel.app), source in `site/`): three pages, Overview, Drug profile and Data quality. Search a drug (atorvastatin, Lipitor, paracetamol), and the page shows its US spending over five years, a state map, its reported side effects with the signals flagged, and its Indian status and ceiling prices. Every number is a SQL query that runs in your browser with DuckDB-WASM. It works on a phone.
- **Power BI report** (`powerbi/PharmaLens.pbip`): the same three pages, on a semantic model whose measures are written in DAX, including PRR and its signal rule.
- **The pipeline** (`src/`, `dbt/`): Python downloads and reads the sources, dbt on DuckDB cleans and matches them, and tests run on every push.

## How the data flows

```mermaid
flowchart LR
  subgraph sources[Free public sources]
    partd[Medicare Part D<br/>CMS]
    medicaid[Medicaid drug utilization<br/>CMS]
    faers[FAERS quarterly files<br/>FDA]
    rxnorm[RxNorm and RxNav<br/>NLM]
    india[NLEM and NPPA Gazette PDFs<br/>Jan Aushadhi sales, IIP]
  end
  actions[GitHub Actions<br/>downloads Part D]
  ingest[Python ingest<br/>python -m pharma_lens]
  lake[(Parquet lake<br/>about 1 GB)]
  dbt[dbt on DuckDB<br/>staging, intermediate,<br/>marts, quality, serve]
  serving[(serving/<br/>15 Parquet files, 9 MB)]
  ci[CI on every push<br/>dbt parse and pytest]
  pbi[Power BI report<br/>reads the repo files]
  site[Live page on Vercel<br/>serves its own copy]

  partd --> actions --> lake
  medicaid --> ingest
  faers --> ingest
  rxnorm --> ingest
  india --> ingest
  ingest --> lake --> dbt --> serving
  serving --> ci
  serving --> pbi
  serving --> site
```

Each source lands as Parquet in a local lake, with a load log of what came from where and when. dbt builds four layers on DuckDB: staging (one model per source file, typed and renamed), intermediate (name matching and FAERS case logic), marts (the star schema below) and serve (the small files the report and page read). The full build needs about 10 GB of downloads, so it runs on my machine when a source publishes something new; CI checks the published files on every push.

The live page copies `serving/` into its own site at deploy time. DuckDB-WASM reads each file with HTTP range requests, so a drug page fetches only the footer and the row groups that hold that drug, not the whole file.

## How drug names are matched

```mermaid
flowchart TD
  ndc[Medicaid NDC] --> ndcmap[RxNorm NDC table,<br/>then RxNav history for retired NDCs]
  fa[FAERS active ingredient,<br/>then drug name] --> lookup[RxNorm names and synonyms,<br/>looked up locally]
  pd[Part D brand and generic names] --> lookup
  inn[NLEM and NPPA names,<br/>British and international spellings] --> split[Split combinations,<br/>fix known PDF typos]
  lookup -->|no match| retry[Retry: doses and forms stripped,<br/>device words removed,<br/>CMS abbreviations spelled out,<br/>cut-off names completed]
  retry -->|no match| rxnav[RxNav name search,<br/>answers saved as dbt seeds]
  split --> rxnav
  ndcmap --> key
  lookup --> key
  retry -->|medium confidence| key
  rxnav -->|every concept found has<br/>the same ingredients| key
  rxnav -->|not in RxNorm| local[local: key,<br/>still joins the Indian sources]
  key[drug_key: RxNorm ingredient ids joined by +<br/>83367 is atorvastatin]
```

Every source names drugs its own way. Medicaid gives product codes (NDCs), Part D gives brand and generic names cut to 30 characters, FAERS gives free text, and the Indian lists use British names (paracetamol, adrenaline, lignocaine). All of them end on the same key: the set of RxNorm ingredients. A combination drug's key joins its ingredient ids with `+`, so the same combination matches whatever order a source writes it in.

A match from a cleaned or completed name is marked medium confidence, and the Data quality page shows how much of each source matched and how. Part D drug spending matches 99.94%, Medicaid dollars 99.7%, FAERS suspect drug mentions 99.8% and NPPA ceiling prices 96.0%.

## The data model

```mermaid
erDiagram
  dim_drug ||--o{ dim_drug_alias : "known as"
  dim_drug ||--o{ fct_partd_spend : "spent on"
  dim_drug ||--o{ fct_partd_state_spend : "spent on, by state"
  dim_us_state ||--o{ fct_partd_state_spend : "in"
  dim_drug ||--o{ fct_medicaid_spend : "reimbursed"
  dim_drug ||--o{ fct_faers_drug_reactions : "reported with"
  dim_drug ||--o{ fct_faers_drug_quarters : "reported in"
  dim_drug ||--o{ fct_india_essential_medicines : "listed as"
  dim_drug ||--o{ fct_india_ceiling_prices : "priced as"

  dim_drug {
    string drug_key PK
    string drug_name
    string key_type
  }
  fct_partd_spend {
    string drug_key FK
    int year
    double total_spending_usd
    bigint claims
    string match_confidence
  }
  fct_medicaid_spend {
    string drug_key FK
    int year
    int quarter
    double total_reimbursed_usd
    bigint suppressed_state_rows
  }
  fct_faers_drug_reactions {
    string drug_key FK
    string reaction_term
    bigint cases
    double prr
    double chi_square
    boolean is_signal
  }
  fct_india_ceiling_prices {
    string drug_key FK
    string dosage_form_strength
    double ceiling_price_inr
    date effective_from
  }
```

One drug dimension sits in the middle of a star. Each fact keeps its source's own grain: Part D by drug and year (and by state), Medicaid by drug and quarter, FAERS by drug and side effect, India by formulation. Jan Aushadhi sales and the production index aren't drug level, so they stand alone. The Power BI model rebuilds the same star from the serve files, with a year table and a side effect table added.

## Safety signals

A signal uses the proportional reporting ratio (PRR): how often a side effect is reported with one drug, against how often it's reported with every other drug. The rule is Evans (2001): PRR at least 2, chi-square at least 4 (with Yates' correction), and at least 3 cases.

- A case counts once, in its latest version, and cases FDA deleted are removed.
- A drug counts when the report names it as a primary or secondary suspect.
- dbt computes PRR. A dbt test and a CI test recompute it from the published counts, and the Power BI model recomputes it again in DAX, shown as a check on its Data quality page.
- Side effect names are FAERS reaction terms, kept under 1,000 different terms in all published files, with no MedDRA grouping or codes. A test fails the build at 1,000.

## Tests

- **dbt**: 86 schema tests plus 14 data tests, for example known drug mappings (atorvastatin, Lipitor, Ozempic), one Part D row per drug and year, every NPPA row matching its notification, Jan Aushadhi totals adding up to the release, and suppressed Medicaid rows carrying no numbers.
- **pytest** (`tests/`), run in CI on every push: unique keys, every drug key known, files staying small, PRR recomputing from the published counts, the signal flag following the rule, and match rates staying above their floors.

## Run it

```
pip install -e .
python -m pharma_lens ingest rxnorm
python -m pharma_lens ingest medicaid --years 2021-2026
python -m pharma_lens ingest rxnav-history
python -m pharma_lens ingest faers --from 2021q1
python -m pharma_lens ingest nlem
python -m pharma_lens ingest nppa
python -m pharma_lens ingest janaushadhi-sales
python -m pharma_lens ingest iip
python -m pharma_lens ingest rxnav-names
cd dbt && dbt build --profiles-dir .
```

Set `PHARMA_LENS_DATA` to keep the data outside the repo.

RxNav's answers are kept in `dbt/seeds`, so a fresh clone needs one `dbt build`. After loading a new FAERS quarter or Part D year, run `dbt build`, then `python -m pharma_lens ingest rxnav-names`, then `dbt build` again: the first build lists the new names the local RxNorm file can't match, and `rxnav-names` looks up only those.

data.cms.gov doesn't answer every network, so Part D downloads run on GitHub Actions (`Part D download`). To use them locally, download the run's `partd-lake` artifact, copy its `partd` folder into `lake/` and add its `_loads/loads.jsonl` lines to the local load log:

```
gh run download <run id> -n partd-lake -D <empty folder>
```

**Live page on your machine.** The dev server serves `site/` and maps `/data/` to `serving/`, with the range requests DuckDB needs:

```
python site/dev_server.py 4173
```

**Power BI.** `python powerbi/build_model.py` and `python powerbi/build_report.py` write the PBIP from code. Open `powerbi/PharmaLens.pbip` in Power BI Desktop and refresh; the model reads the Parquet files from this repo.

## Notes on the sources

Part D has no product codes, only brand and generic names, so it's matched to RxNorm by name. Drug totals use the "Overall" rows; the per-manufacturer rows repeat the same spend.

Part D names need some help first:

- Brand names often carry the device ("Trelegy Ellipta", "Lantus Solostar"), so device words are removed for a second try.
- CMS cuts generic names to 30 characters and abbreviates them ("Sod Phenylbutyrat", "Olmesartan/Amlodipin/HCThiazid"). Abbreviations are spelled out from a hand-kept list (`dbt/seeds/partd_name_fixes.csv`). A cut-off word is completed only when exactly one RxNorm ingredient starts that way. These matches are marked medium confidence.
- Pen needles, syringes and insulin pump pods are supplies, not drugs. They're flagged (`dbt/seeds/partd_supplies.csv`) and kept out of the drug match rate.

FAERS and Part D names the local RxNorm file can't match go to RxNav's name search through `rxnav-names`. RxNav also knows withdrawn drugs (voxelotor), salt names (tiotropium bromide) and brands with the device in the name. A name counts only when every concept RxNav finds for it has the same ingredients.

`rxnav-history` looks up old Medicaid NDCs that the current RxNorm release no longer lists. Its answers are saved in `dbt/seeds`, so each NDC is only looked up once.

Medicaid suppresses rows with small counts, and about half of all state rows have every number blank. They're never treated as zero: Medicaid totals are a floor, and the suppressed share is kept next to them.

The essential medicines list (NLEM 2022) and the NPPA ceiling prices only come as Gazette PDFs. The pipeline reads each table cell by its position on the page, then checks every row: the serial numbers run 1 to n with no gaps, prices and dates have the right shape, and the row count matches the PDF. I also checked each row against a second, independent reading of the PDF text.

Indian lists use British and international names (paracetamol, adrenaline, lignocaine) and write combinations as "Lignocaine (A) + Adrenaline (B)". `rxnav-names` splits each name into ingredients and looks every spelling up in RxNorm through RxNav; the answers are saved in `dbt/seeds`. A name gets an RxNorm key only when every ingredient is found. Vaccines, blood products, devices and medicines RxNorm doesn't have (teneligliptin, for example) get a `local:` key instead, so they still join across the Indian sources. Typos and missing spaces in the PDF text are fixed by hand in `dbt/seeds/india_name_corrections.csv`, each with its reason.

The production index changed base year: the old series (2011-12 = 100) ends in March 2026 and the new one (2022-23 = 100) starts in April 2023. They're kept as two series, never joined into one line.

US and Indian figures are never compared, and there's no "reports per prescription" rate. Jan Aushadhi sales are government generic store sales and the production index is a volume index; neither is India's drug sales.

## Decisions

Short records of the choices that shaped the project, in `docs/decisions/`:

1. [Free, open and reusable sources only](docs/decisions/0001-free-open-sources-only.md)
2. [One drug key: the RxNorm ingredient set](docs/decisions/0002-rxnorm-ingredient-set-as-drug-key.md)
3. [Side effect names under 1,000 terms](docs/decisions/0003-side-effect-terms-under-1000.md)
4. [Signals by PRR with the Evans rule](docs/decisions/0004-prr-evans-signal-rule.md)
5. [Part D downloads on GitHub Actions](docs/decisions/0005-partd-downloads-on-github-actions.md)
6. [The live page serves its own copy of the files](docs/decisions/0006-live-page-serves-its-own-files.md)
7. [No scheduled full refresh](docs/decisions/0007-no-scheduled-full-refresh.md)
8. [Suppressed Medicaid rows are never zero](docs/decisions/0008-suppressed-medicaid-rows-never-zero.md)
9. [No cross-country comparisons](docs/decisions/0009-no-cross-country-comparisons.md)

## Sources and credits

- Medicare Part D and Medicaid State Drug Utilization Data: Centers for Medicare & Medicaid Services, public domain.
- FDA Adverse Event Reporting System: data provided by the U.S. Food and Drug Administration. A report doesn't prove a drug caused the event.
- This product uses publicly available data from the U.S. National Library of Medicine (NLM), National Institutes of Health, Department of Health and Human Services; NLM is not responsible for the product and does not endorse or recommend this or any other product. Drug names and ids come from a monthly RxNorm release and may not reflect NLM's most current data.
- National List of Essential Medicines 2022 and ceiling price notifications: Ministry of Health and Family Welfare and National Pharmaceutical Pricing Authority, Government of India, from the Gazette copies on nppa.gov.in.
- Jan Aushadhi sales by state: Press Information Bureau, Government of India (reply in the Lok Sabha, 12 December 2025).
- Index of Industrial Production: Ministry of Statistics and Programme Implementation (MoSPI), Government of India, eSankhyiki API.
- Side effect names are MedDRA preferred terms as FDA publishes them in FAERS, fewer than 1,000 of them, with no MedDRA codes or grouping. No MedDRA files are used.
- MedDRA® the Medical Dictionary for Regulatory Activities terminology is the international medical terminology developed under the auspices of the International Council for Harmonisation of Technical Requirements for Pharmaceuticals for Human Use (ICH). MedDRA® trademark is registered by ICH.
- The live page uses DuckDB-WASM and Observable Plot, loaded from jsDelivr.
- None of these publishers endorses or is linked to this project. Figures are reproduced as published, apart from the matching and totals the pipeline adds.

Not medical advice.
