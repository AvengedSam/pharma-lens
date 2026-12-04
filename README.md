# Pharma Lens

Work in progress. A data platform on free public drug data: US spend (Medicare Part D, Medicaid), drug safety signals from FDA adverse event reports, and an India lens (essential medicines and ceiling prices). Every drug is matched to one standard name from RxNorm.

## Run it

```
pip install -e .
python -m pharma_lens ingest rxnorm
python -m pharma_lens ingest medicaid --years 2021-2026
python -m pharma_lens ingest rxnav-history
python -m pharma_lens ingest faers --from 2021q1
cd dbt && dbt build --profiles-dir .
```

Set `PHARMA_LENS_DATA` to keep the data outside the repo. Part D downloads run on GitHub Actions (`Part D download`).

`rxnav-history` looks up old Medicaid NDCs that the current RxNorm release no longer lists. Its answers are saved in `dbt/seeds`, so each NDC is only looked up once.

## Sources and credits

- Medicare Part D and Medicaid State Drug Utilization Data: Centers for Medicare & Medicaid Services, public domain.
- FDA Adverse Event Reporting System: data provided by the U.S. Food and Drug Administration. A report doesn't prove a drug caused the event.
- This product uses publicly available data from the U.S. National Library of Medicine (NLM), National Institutes of Health, Department of Health and Human Services; NLM is not responsible for the product and does not endorse or recommend this or any other product.
- MedDRA® the Medical Dictionary for Regulatory Activities terminology is the international medical terminology developed under the auspices of the International Council for Harmonisation of Technical Requirements for Pharmaceuticals for Human Use (ICH). MedDRA® trademark is registered by ICH.

Not medical advice.
