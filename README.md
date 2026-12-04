# Pharma Lens

Work in progress. A data platform on free public drug data: US spend (Medicare Part D, Medicaid), drug safety signals from FDA adverse event reports, and an India lens (essential medicines and ceiling prices). Every drug is matched to one standard name from RxNorm.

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

Part D has no product codes, only brand and generic names, so it's matched to RxNorm by name. Drug totals use the "Overall" rows; the per-manufacturer rows repeat the same spend.

Part D names need some help first:

- Brand names often carry the device ("Trelegy Ellipta", "Lantus Solostar"), so device words are removed for a second try.
- CMS cuts generic names to 30 characters and abbreviates them ("Sod Phenylbutyrat", "Olmesartan/Amlodipin/HCThiazid"). Abbreviations are spelled out from a hand-kept list (`dbt/seeds/partd_name_fixes.csv`). A cut-off word is completed only when exactly one RxNorm ingredient starts that way. These matches are marked medium confidence.
- Pen needles, syringes and insulin pump pods are supplies, not drugs. They're flagged (`dbt/seeds/partd_supplies.csv`) and kept out of the drug match rate.

FAERS and Part D names the local RxNorm file can't match go to RxNav's name search through `rxnav-names`. RxNav also knows withdrawn drugs (voxelotor), salt names (tiotropium bromide) and brands with the device in the name. A name counts only when every concept RxNav finds for it has the same ingredients.

`rxnav-history` looks up old Medicaid NDCs that the current RxNorm release no longer lists. Its answers are saved in `dbt/seeds`, so each NDC is only looked up once.

The essential medicines list (NLEM 2022) and the NPPA ceiling prices only come as Gazette PDFs. The pipeline reads each table cell by its position on the page, then checks every row: the serial numbers run 1 to n with no gaps, prices and dates have the right shape, and the row count matches the PDF. I also checked each row against a second, independent reading of the PDF text.

Indian lists use British and international names (paracetamol, adrenaline, lignocaine) and write combinations as "Lignocaine (A) + Adrenaline (B)". `rxnav-names` splits each name into ingredients and looks every spelling up in RxNorm through RxNav; the answers are saved in `dbt/seeds`. A name gets an RxNorm key only when every ingredient is found. Vaccines, blood products, devices and medicines RxNorm doesn't have (teneligliptin, for example) get a `local:` key instead, so they still join across the Indian sources. Typos and missing spaces in the PDF text are fixed by hand in `dbt/seeds/india_name_corrections.csv`, each with its reason.

## Sources and credits

- Medicare Part D and Medicaid State Drug Utilization Data: Centers for Medicare & Medicaid Services, public domain.
- FDA Adverse Event Reporting System: data provided by the U.S. Food and Drug Administration. A report doesn't prove a drug caused the event.
- This product uses publicly available data from the U.S. National Library of Medicine (NLM), National Institutes of Health, Department of Health and Human Services; NLM is not responsible for the product and does not endorse or recommend this or any other product.
- National List of Essential Medicines 2022 and ceiling price notifications: Ministry of Health and Family Welfare and National Pharmaceutical Pricing Authority, Government of India, from the Gazette copies on nppa.gov.in.
- Jan Aushadhi sales by state: Press Information Bureau, Government of India (reply in the Lok Sabha, 12 December 2025).
- Index of Industrial Production: Ministry of Statistics and Programme Implementation (MoSPI), Government of India, eSankhyiki API.
- MedDRA® the Medical Dictionary for Regulatory Activities terminology is the international medical terminology developed under the auspices of the International Council for Harmonisation of Technical Requirements for Pharmaceuticals for Human Use (ICH). MedDRA® trademark is registered by ICH.

Not medical advice.
