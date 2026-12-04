"""Writes the Power BI semantic model (TMDL) for the files in serving/.

Run from the repo root: python powerbi/build_model.py [serving base URL]
The model reads the Parquet files from the URL in the ServingFolder parameter (the repo on
GitHub by default).
"""

import uuid
from pathlib import Path

MODEL = Path(__file__).resolve().parent / "PharmaLens.SemanticModel"
GITHUB_URL = "https://raw.githubusercontent.com/AvengedSam/pharma-lens/main/serving/"
DEFINITION = MODEL / "definition"
NAMESPACE = uuid.UUID("6f1c2a52-6a37-4d4e-9d0b-6f0a3b0c9e11")
T = "\t"


def tag(*parts: str) -> str:
    """Stable lineage tags, so a rebuild doesn't show every object as changed."""
    return str(uuid.uuid5(NAMESPACE, "/".join(parts)))


# table name, serving file, [(column, source column, data type, format, hidden, summarize)]
MONEY = "\\$#,0"
COUNT = "#,0"
TABLES = [
    ("Drug", "drugs", [
        ("drug_key", "drug_key", "string", None, True, None),
        ("Drug", "drug_name", "string", None, False, None),
        ("Key type", "key_type", "string", None, True, None),
        ("In Part D", "has_partd", "boolean", None, False, None),
        ("In Medicaid", "has_medicaid", "boolean", None, False, None),
        ("In FAERS", "has_faers", "boolean", None, False, None),
        ("On India essential medicines list", "is_essential_medicine_india", "boolean", None, False, None),
        ("Has India ceiling price", "has_ceiling_price_india", "boolean", None, False, None),
        ("Part D spending latest year (USD)", "partd_spend_latest_year_usd", "double", MONEY, True, "sum"),
        ("FAERS cases", "faers_cases", "int64", COUNT, True, "sum"),
    ]),
    ("State", "us_states", [
        ("State code", "state_code", "string", None, False, None),
        ("State FIPS", "state_fips", "string", None, True, None),
        ("State", "state_name", "string", None, False, None),
        ("Tile row", "tile_row", "int64", None, True, "none"),
        ("Tile column", "tile_col", "int64", None, True, "none"),
    ]),
    ("Side effect", "side_effect_terms", [
        ("Side effect", "reaction_term", "string", None, False, None),
        ("Cases", "cases", "int64", COUNT, True, "sum"),
        ("Drugs flagged", "flagged_drugs", "int64", COUNT, True, "sum"),
    ]),
    ("US spend", "us_spend_yearly", [
        ("drug_key", "drug_key", "string", None, True, None),
        ("Year", "year", "int64", "0", True, "none"),
        ("Part D spending (USD)", "partd_spending_usd", "double", MONEY, True, "sum"),
        ("Part D claim count", "partd_claims", "int64", COUNT, True, "sum"),
        ("Medicaid reimbursed (USD)", "medicaid_reimbursed_usd", "double", MONEY, True, "sum"),
        ("Medicaid prescriptions", "medicaid_prescriptions", "int64", COUNT, True, "sum"),
        ("Medicaid suppressed row share", "medicaid_suppressed_share", "double", "0.0%", True, "none"),
        ("Medicaid quarters", "medicaid_quarters", "int64", "0", True, "none"),
    ]),
    ("US state spend", "us_state_spend", [
        ("drug_key", "drug_key", "string", None, True, None),
        ("Year", "year", "int64", "0", True, "none"),
        ("State code", "state_code", "string", None, True, None),
        ("Drug cost (USD)", "total_drug_cost_usd", "double", MONEY, True, "sum"),
        ("Claims", "claims", "int64", COUNT, True, "sum"),
    ]),
    ("Side effects", "side_effects", [
        ("drug_key", "drug_key", "string", None, True, None),
        ("reaction_term", "reaction_term", "string", None, True, None),
        ("Cases", "cases", "int64", COUNT, True, "sum"),
        ("PRR stored", "prr", "double", "0.00", True, "none"),
        ("Chi-square stored", "chi_square", "double", "#,0.0", True, "none"),
        ("Is signal", "is_signal", "boolean", None, True, None),
    ]),
    ("Side effects by quarter", "side_effects_quarterly", [
        ("drug_key", "drug_key", "string", None, True, None),
        ("Quarter", "quarter_start", "dateTime", "mmm yyyy", False, None),
        ("Cases", "cases", "int64", COUNT, True, "sum"),
    ]),
    ("FAERS totals", "side_effect_totals", [
        ("Total cases", "total_cases", "int64", COUNT, True, "none"),
        ("First quarter", "first_quarter_start", "dateTime", "mmm yyyy", True, None),
        ("Last quarter", "last_quarter_start", "dateTime", "mmm yyyy", True, None),
        ("Published terms", "published_terms", "int64", COUNT, True, "none"),
    ]),
    ("India essential medicines", "india_essential_medicines", [
        ("drug_key", "drug_key", "string", None, True, None),
        ("Medicine", "medicine", "string", None, False, None),
        ("Dosage form and strength", "dosage_form_strength", "string", None, False, None),
        ("Section number", "section_number", "int64", "0", True, "none"),
        ("Section", "section_name", "string", None, False, None),
        ("Subsection", "subsection_name", "string", None, True, None),
        ("Level of care", "level_of_care", "string", None, False, None),
        ("Primary care", "is_primary_care", "boolean", None, True, None),
        ("Secondary care", "is_secondary_care", "boolean", None, True, None),
        ("Tertiary care", "is_tertiary_care", "boolean", None, True, None),
        ("Edition", "edition", "string", None, True, None),
        ("Notified on", "notified_on", "dateTime", "d mmm yyyy", True, None),
    ]),
    ("India ceiling prices", "india_ceiling_prices", [
        ("drug_key", "drug_key", "string", None, True, None),
        ("Medicine", "medicine", "string", None, False, None),
        ("Dosage form and strength", "dosage_form_strength", "string", None, False, None),
        ("Unit", "unit", "string", None, False, None),
        ("Ceiling price (INR)", "ceiling_price_inr", "double", "#,0.00", False, "none"),
        ("Notification", "notification", "string", None, True, None),
        ("Notified on", "notified_on", "dateTime", "d mmm yyyy", True, None),
        ("Effective from", "effective_from", "dateTime", "d mmm yyyy", True, None),
        ("Row number", "sl_no", "int64", "0", True, "none"),
    ]),
    ("Jan Aushadhi sales", "india_janaushadhi_sales", [
        ("State", "state", "string", None, False, None),
        ("Financial year", "financial_year", "string", None, False, None),
        ("Financial year start", "financial_year_start", "int64", "0", True, "none"),
        ("Sales (crore INR)", "sales_crore_inr", "double", "#,0.0", True, "sum"),
        ("Release", "release", "string", None, True, None),
        ("Released on", "released_on", "dateTime", "d mmm yyyy", True, None),
    ]),
    ("Pharma production", "india_pharma_production", [
        ("Base year", "base_year", "string", None, False, None),
        ("Month", "month_start", "dateTime", "mmm yyyy", False, None),
        ("Index", "index_value", "double", "0.0", True, "none"),
        ("Growth rate (%)", "growth_rate_pct", "double", "0.0", True, "none"),
    ]),
    ("Match rates", "match_rates", [
        ("Source", "source", "string", None, False, None),
        ("Measure", "measure", "string", None, False, None),
        ("Total", "total", "int64", COUNT, False, "sum"),
        ("Matched", "matched", "int64", COUNT, False, "sum"),
        ("Matched share stored", "matched_share", "double", "0.00%", True, "none"),
    ]),
    ("Source freshness", "source_freshness", [
        ("Source", "source", "string", None, False, None),
        ("Publisher", "publisher", "string", None, False, None),
        ("Latest period", "latest_period", "string", None, False, None),
        ("Latest period end", "latest_period_end", "dateTime", "d mmm yyyy", False, None),
        ("Rows", "rows", "int64", COUNT, False, "sum"),
    ]),
]

SORT_BY = {("Jan Aushadhi sales", "Financial year"): "Financial year start"}

# calculated columns: table -> [(name, expression, data type)]
CALCULATED_COLUMNS = {
    "Side effects": [
        ("Signal status", "IF ( 'Side effects'[Is signal], \"Signal\", \"Below the signal rule\" )", "string"),
    ],
    "Match rates": [
        ("Source name", """SWITCH (
    'Match rates'[Source],
    "partd", "Medicare Part D",
    "medicaid", "Medicaid",
    "faers", "FAERS",
    "nlem", "India essential medicines",
    "nppa", "NPPA ceiling prices",
    'Match rates'[Source]
)""", "string"),
    ],
}


def change_label(current: str, prior: str) -> str:
    """DAX for '▲ 8.4% vs 2023': an arrow, the change from the year before, and that year."""
    return f"""VAR LatestYear = [Latest Part D year]
VAR LatestValue = {current}
VAR PriorValue = {prior}
VAR Change = DIVIDE ( LatestValue - PriorValue, PriorValue )
RETURN
    IF (
        NOT ISBLANK ( Change ),
        IF ( Change >= 0, UNICHAR ( 9650 ), UNICHAR ( 9660 ) ) & " "
            & FORMAT ( ABS ( Change ), "0.0%" ) & " vs " & ( LatestYear - 1 )
    )"""


def match_share(source: str, measure: str) -> str:
    """DAX for the matched share of one row of the match rates table."""
    return (f"CALCULATE ( [Matched share], 'Match rates'[Source] = \"{source}\", "
            f"'Match rates'[Measure] = \"{measure}\" )")


def static_text(text: str) -> str:
    """A measure that returns fixed text, for card captions."""
    return '"' + text.replace('"', '""') + '"'

# measures: table -> [(name, expression, format, description)]
MEASURES = {
    "US spend": [
        ("Part D spending", "SUM ( 'US spend'[Part D spending (USD)] )", MONEY,
         "Medicare Part D gross drug spending, summed over brands."),
        ("Medicaid reimbursed", "SUM ( 'US spend'[Medicaid reimbursed (USD)] )", MONEY,
         "Medicaid amount reimbursed, state rows CMS did not suppress."),
        ("Part D claims", "SUM ( 'US spend'[Part D claim count] )", COUNT, None),
        ("Latest Part D year",
         "CALCULATE ( MAX ( 'US spend'[Year] ), REMOVEFILTERS ( 'Year' ), NOT ISBLANK ( 'US spend'[Part D spending (USD)] ) )",
         "0", "The latest year with Part D spending for the drugs in the current filter."),
        ("Part D spending, latest year",
         "VAR LatestYear = [Latest Part D year]\nRETURN\n    CALCULATE ( [Part D spending], REMOVEFILTERS ( 'Year' ), 'Year'[Year] = LatestYear )",
         MONEY, None),
        ("Part D spending, latest year label",
         "\"Part D spending, \" & [Latest Part D year]", None, None),
        ("Medicaid suppressed share",
         "AVERAGE ( 'US spend'[Medicaid suppressed row share] )", "0.0%",
         "Average share of state rows CMS suppressed (fewer than 11 prescriptions). Suppressed rows carry no spend, so Medicaid totals are a floor."),
        ("Part D spending, prior year",
         "VAR LatestYear = [Latest Part D year]\nRETURN\n    CALCULATE ( [Part D spending], REMOVEFILTERS ( 'Year' ), 'Year'[Year] = LatestYear - 1 )",
         MONEY, None),
        ("Part D spending change",
         change_label("[Part D spending, latest year]", "[Part D spending, prior year]"), None,
         "Change in Part D spending from the year before, as an arrow and a percentage."),
        ("Part D claims, latest year",
         "VAR LatestYear = [Latest Part D year]\nRETURN\n    CALCULATE ( [Part D claims], REMOVEFILTERS ( 'Year' ), 'Year'[Year] = LatestYear )",
         COUNT, None),
        ("Part D claims, prior year",
         "VAR LatestYear = [Latest Part D year]\nRETURN\n    CALCULATE ( [Part D claims], REMOVEFILTERS ( 'Year' ), 'Year'[Year] = LatestYear - 1 )",
         COUNT, None),
        ("Part D claims change",
         change_label("[Part D claims, latest year]", "[Part D claims, prior year]"), None,
         "Change in Part D claims from the year before, as an arrow and a percentage."),
        ("Part D spending (USD millions)", "DIVIDE ( [Part D spending], 1000000 )", "#,0", None),
        ("Top drug by Part D spending", """VAR LatestYear = [Latest Part D year]
VAR Ranked =
    TOPN (
        1,
        ALL ( 'Drug'[Drug] ),
        CALCULATE ( [Part D spending], REMOVEFILTERS ( 'Year' ), 'Year'[Year] = LatestYear ),
        DESC
    )
RETURN
    MAXX ( Ranked, 'Drug'[Drug] )""", None, "The drug with the most Medicare Part D spending in the latest year."),
        ("Top drug by Part D spending, sentence", """VAR LatestYear = [Latest Part D year]
VAR TopDrug = [Top drug by Part D spending]
VAR TopSpend =
    CALCULATE ( [Part D spending], REMOVEFILTERS ( 'Year' ), 'Year'[Year] = LatestYear, 'Drug'[Drug] = TopDrug )
VAR AllSpend =
    CALCULATE ( [Part D spending], REMOVEFILTERS ( 'Year' ), 'Year'[Year] = LatestYear, REMOVEFILTERS ( 'Drug' ) )
RETURN
    "$" & FORMAT ( DIVIDE ( TopSpend, 1000000000 ), "0.0" ) & " billion in " & LatestYear & ", "
        & FORMAT ( DIVIDE ( TopSpend, AllSpend ), "0.0%" ) & " of all Part D drug spending.\"""", None, None),
    ],
    "US state spend": [
        ("State drug cost", "SUM ( 'US state spend'[Drug cost (USD)] )", MONEY,
         "Medicare Part D drug cost in the state."),
        ("State drug cost, latest year",
         "VAR LatestYear = [Latest Part D year]\nRETURN\n    CALCULATE ( [State drug cost], REMOVEFILTERS ( 'Year' ), 'Year'[Year] = LatestYear )",
         MONEY, "Medicare Part D drug cost in the state, latest year."),
    ],
    "State": [
        ("Tile x", "MAX ( 'State'[Tile column] )", "0", "Column of the state in the tile map."),
        ("Tile y", "MAX ( 'State'[Tile row] )", "0", "Row of the state in the tile map."),
        ("State tile label", "IF ( HASONEVALUE ( 'State'[State code] ), VALUES ( 'State'[State code] ) )", None,
         "The state's two-letter code, for the tile map cell it sits in."),
    ],
    "Side effects": [
        ("Cases with side effect", "SUM ( 'Side effects'[Cases] )", COUNT,
         "FAERS cases that name the drug as a suspect and report the side effect (a)."),
        ("Drug cases", "SUM ( 'Drug'[FAERS cases] )", COUNT,
         "FAERS cases that name the drug as a suspect and report at least one side effect."),
        ("Side effect cases", "SUM ( 'Side effect'[Cases] )", COUNT,
         "FAERS cases that report the side effect, with any suspect drug."),
        ("All cases", "MAX ( 'FAERS totals'[Total cases] )", COUNT,
         "FAERS cases with a matched suspect drug and at least one side effect: the base for every PRR."),
        ("PRR", """VAR WithBoth = [Cases with side effect]
VAR WithDrug = [Drug cases]
VAR WithSideEffect = [Side effect cases]
VAR AllCases = [All cases]
RETURN
    IF (
        HASONEVALUE ( 'Drug'[drug_key] )
            && HASONEVALUE ( 'Side effect'[Side effect] )
            && WithBoth >= 3,
        DIVIDE (
            DIVIDE ( WithBoth, WithDrug ),
            DIVIDE ( WithSideEffect - WithBoth, AllCases - WithDrug )
        )
    )""", "0.00",
         "Proportional reporting ratio: how much more often the side effect is reported with this drug than with all other drugs. Recomputed here from the counts; the dbt model stores the same number."),
        ("Chi-square", """VAR WithBoth = CONVERT ( [Cases with side effect], DOUBLE )
VAR WithDrug = CONVERT ( [Drug cases], DOUBLE )
VAR WithSideEffect = CONVERT ( [Side effect cases], DOUBLE )
VAR AllCases = CONVERT ( [All cases], DOUBLE )
VAR DrugOnly = WithDrug - WithBoth
VAR SideEffectOnly = WithSideEffect - WithBoth
VAR Neither = AllCases - WithDrug - WithSideEffect + WithBoth
VAR Numerator =
    AllCases * POWER ( MAX ( ABS ( WithBoth * Neither - DrugOnly * SideEffectOnly ) - AllCases / 2, 0 ), 2 )
VAR Denominator = WithDrug * ( AllCases - WithDrug ) * WithSideEffect * ( AllCases - WithSideEffect )
RETURN
    IF (
        HASONEVALUE ( 'Drug'[drug_key] )
            && HASONEVALUE ( 'Side effect'[Side effect] )
            && WithBoth >= 3,
        DIVIDE ( Numerator, Denominator )
    )""", "#,0.0", "Chi-square with Yates' correction."),
        ("Signal", """IF (
    [PRR] >= 2 && [Chi-square] >= 4 && [Cases with side effect] >= 3,
    "Signal"
)""", None,
         "Evans (2001) rule: PRR at least 2, chi-square at least 4, at least 3 cases. A signal means the side effect is reported unusually often with the drug. It doesn't prove the drug caused it."),
        ("Side effect pairs", "COUNTROWS ( 'Side effects' )", COUNT, None),
        ("Side effect signals", "CALCULATE ( COUNTROWS ( 'Side effects' ), 'Side effects'[Is signal] = TRUE () )", COUNT,
         "Drug and side effect pairs that meet the signal rule."),
        ("FAERS cases analysed", "[All cases]", COUNT,
         "FAERS cases with a matched suspect drug and at least one side effect."),
        ("FAERS cases naming this drug", "[Drug cases]", COUNT,
         "FAERS cases that name the drug as a suspect and report at least one side effect."),
        ("PRR largest difference from dbt", """VAR AllCases = [All cases]
RETURN
    MAXX (
        'Side effects',
        VAR WithBoth = 'Side effects'[Cases]
        VAR WithDrug = RELATED ( 'Drug'[FAERS cases] )
        VAR WithSideEffect = RELATED ( 'Side effect'[Cases] )
        VAR Recomputed =
            DIVIDE (
                DIVIDE ( WithBoth, WithDrug ),
                DIVIDE ( WithSideEffect - WithBoth, AllCases - WithDrug )
            )
        RETURN
            IF ( NOT ISBLANK ( Recomputed ), ABS ( 'Side effects'[PRR stored] - Recomputed ) )
    )""", "0.0000",
         "Largest gap between the PRR stored by dbt and the PRR recomputed in DAX from the published counts. Should be under 0.0001 (rounding)."),
        ("PRR check result", """IF (
    [PRR largest difference from dbt] < 0.001,
    "Passed",
    "Check failed"
)""", None, "Passed when every PRR recomputed in DAX matches the PRR dbt stored, to within 0.001."),
        ("PRR check note", '"Largest gap " & FORMAT ( [PRR largest difference from dbt], "0.00000" ) & " vs dbt"', None, None),
        ("FAERS period", """VAR FirstQuarter = MIN ( 'FAERS totals'[First quarter] )
VAR LastQuarter = MAX ( 'FAERS totals'[Last quarter] )
RETURN
    "Received " & YEAR ( FirstQuarter ) & " Q" & QUARTER ( FirstQuarter )
        & " to " & YEAR ( LastQuarter ) & " Q" & QUARTER ( LastQuarter )""", None, None),
        ("Side effect signals, all pairs note",
         "\"of \" & FORMAT ( [Side effect pairs], \"#,0\" ) & \" pairs checked\"", None, None),
        ("Side effect signals, this drug note",
         "\"of \" & FORMAT ( [Side effect pairs], \"#,0\" ) & \" side effects reported\"", None, None),
        ("Most reported side effect", """VAR Ranked =
    TOPN ( 1, ALL ( 'Side effect'[Side effect] ), CALCULATE ( SUM ( 'Side effect'[Cases] ) ), DESC )
RETURN
    MAXX ( Ranked, 'Side effect'[Side effect] )""", None, "The side effect in the most FAERS cases, with any suspect drug."),
        ("Most reported side effect, sentence", """VAR TopTerm = [Most reported side effect]
VAR TopCases = CALCULATE ( SUM ( 'Side effect'[Cases] ), 'Side effect'[Side effect] = TopTerm )
RETURN
    FORMAT ( TopCases, "#,0" ) & " cases report it, "
        & FORMAT ( DIVIDE ( TopCases, [All cases] ), "0.0%" ) & " of all cases analysed.\"""", None, None),
        ("Most reported side effect for this drug", """VAR Reported =
    FILTER ( ALL ( 'Side effect'[Side effect] ), NOT ISBLANK ( [Cases with side effect] ) )
VAR Ranked = TOPN ( 1, Reported, [Cases with side effect], DESC )
RETURN
    IF ( HASONEVALUE ( 'Drug'[drug_key] ), MAXX ( Ranked, 'Side effect'[Side effect] ) )""", None, None),
        ("Most reported side effect for this drug, sentence", """VAR TopTerm = [Most reported side effect for this drug]
VAR TopCases = CALCULATE ( [Cases with side effect], 'Side effect'[Side effect] = TopTerm )
VAR DrugCases = [Drug cases]
RETURN
    IF (
        NOT ISBLANK ( TopTerm ),
        FORMAT ( TopCases, "#,0" ) & " of the " & FORMAT ( DrugCases, "#,0" ) & " cases naming this drug ("
            & FORMAT ( DIVIDE ( TopCases, DrugCases ), "0%" ) & ") report it."
    )""", None, None),
        ("Strongest signal for this drug", """VAR Signals = FILTER ( 'Side effects', 'Side effects'[Is signal] )
VAR Ranked = TOPN ( 1, Signals, 'Side effects'[Chi-square stored], DESC, 'Side effects'[Cases], DESC )
RETURN
    IF (
        HASONEVALUE ( 'Drug'[drug_key] ),
        COALESCE ( MAXX ( Ranked, 'Side effects'[reaction_term] ), "None" )
    )""", None, "The signal with the highest chi-square for the drug."),
        ("Strongest signal for this drug, sentence", """VAR Signals = FILTER ( 'Side effects', 'Side effects'[Is signal] )
VAR Ranked = TOPN ( 1, Signals, 'Side effects'[Chi-square stored], DESC, 'Side effects'[Cases], DESC )
VAR TopPrr = MAXX ( Ranked, 'Side effects'[PRR stored] )
VAR TopCases = MAXX ( Ranked, 'Side effects'[Cases] )
RETURN
    IF (
        HASONEVALUE ( 'Drug'[drug_key] ),
        IF (
            ISBLANK ( TopPrr ),
            "No side effect meets the signal rule for this drug.",
            "Reported " & FORMAT ( TopPrr, "0.0" ) & " times as often as with other drugs, in "
                & FORMAT ( TopCases, "#,0" ) & " cases."
        )
    )""", None, None),
    ],
    "Side effects by quarter": [
        ("Cases by quarter", "SUM ( 'Side effects by quarter'[Cases] )", COUNT,
         "FAERS cases naming the drug as a suspect, by the quarter FDA first received them."),
    ],
    "Drug": [
        ("Drugs covered", "COUNTROWS ( 'Drug' )", COUNT, "Drugs with data in at least one source."),
        ("Selected drug", "SELECTEDVALUE ( 'Drug'[Drug], \"Pick a drug\" )", None, None),
        ("Drugs covered note", static_text("with data in at least one source"), None, None),
    ],
    "India essential medicines": [
        ("India essential medicine formulations", "COUNTROWS ( 'India essential medicines' )", COUNT,
         "Formulations of the drug on India's National List of Essential Medicines 2022."),
        ("India status for this drug", """VAR Listed = [India essential medicine formulations]
VAR Priced = [India ceiling price formulations]
RETURN
    IF (
        HASONEVALUE ( 'Drug'[drug_key] ),
        IF (
            Listed > 0,
            "On India's essential medicines list (" & Listed & IF ( Listed = 1, " formulation)", " formulations)" ),
            "Not on India's essential medicines list"
        )
            & SWITCH (
                TRUE (),
                Priced > 1, ". NPPA sets a ceiling price for " & Priced & " formulations.",
                Priced = 1, ". NPPA sets a ceiling price for 1 formulation.",
                ". No NPPA ceiling price."
            )
    )""", None, None),
    ],
    "India ceiling prices": [
        ("India ceiling price formulations", "COUNTROWS ( 'India ceiling prices' )", COUNT,
         "Formulations of the drug with an NPPA ceiling price."),
    ],
    "Jan Aushadhi sales": [
        ("Jan Aushadhi store sales", "SUM ( 'Jan Aushadhi sales'[Sales (crore INR)] )", "#,0.0",
         "Sales through Jan Aushadhi stores (government generic medicine stores), crore INR. Not India's drug sales."),
    ],
    "Pharma production": [
        ("Production index", "AVERAGE ( 'Pharma production'[Index] )", "0.0",
         "Index of Industrial Production, manufacture of pharmaceuticals. A production volume index, not sales."),
        ("Production index, latest month", """VAR LatestMonth = CALCULATE ( MAX ( 'Pharma production'[Month] ), REMOVEFILTERS ( 'Pharma production' ) )
VAR LatestBase =
    CALCULATE (
        MAX ( 'Pharma production'[Base year] ),
        REMOVEFILTERS ( 'Pharma production' ),
        'Pharma production'[Month] = LatestMonth
    )
RETURN
    CALCULATE (
        AVERAGE ( 'Pharma production'[Index] ),
        REMOVEFILTERS ( 'Pharma production' ),
        'Pharma production'[Month] = LatestMonth,
        'Pharma production'[Base year] = LatestBase
    )""", "0.0", None),
        ("Production index, sentence", """VAR LatestMonth = CALCULATE ( MAX ( 'Pharma production'[Month] ), REMOVEFILTERS ( 'Pharma production' ) )
VAR LatestBase =
    CALCULATE (
        MAX ( 'Pharma production'[Base year] ),
        REMOVEFILTERS ( 'Pharma production' ),
        'Pharma production'[Month] = LatestMonth
    )
VAR Growth =
    CALCULATE (
        AVERAGE ( 'Pharma production'[Growth rate (%)] ),
        REMOVEFILTERS ( 'Pharma production' ),
        'Pharma production'[Month] = LatestMonth,
        'Pharma production'[Base year] = LatestBase
    )
VAR GrowthText =
    IF (
        NOT ISBLANK ( Growth ),
        IF ( Growth >= 0, " Up ", " Down " ) & FORMAT ( ABS ( Growth ), "0.0" ) & "% on a year earlier."
    )
RETURN
    FORMAT ( LatestMonth, "mmm yyyy" ) & ", base " & LatestBase & " = 100."
        & GrowthText & " Volume, not sales.\"""", None, None),
    ],
    "Match rates": [
        ("Matched share", "DIVIDE ( SUM ( 'Match rates'[Matched] ), SUM ( 'Match rates'[Total] ) )", "0.00%", None),
        ("Part D spending matched", match_share("partd", "Spending USD on drugs, all years (annual file)"), "0.0%",
         "Share of Part D drug spending whose brand and generic names matched a drug."),
        ("Medicaid spending matched", match_share("medicaid", "Reimbursed USD (unsuppressed rows)"), "0.0%",
         "Share of Medicaid reimbursed dollars whose NDC matched a drug."),
        ("FAERS mentions matched", match_share("faers", "Primary suspect drug mentions"), "0.0%",
         "Share of FAERS primary suspect drug mentions that matched a drug."),
        ("India ceiling prices matched", match_share("nppa", "Ceiling prices (formulations)"), "0.0%",
         "Share of NPPA ceiling price formulations that matched a drug."),
        ("Part D spending matched note", static_text("of Part D drug spending"), None, None),
        ("Medicaid spending matched note", static_text("of Medicaid dollars"), None, None),
        ("FAERS mentions matched note", static_text("of suspect drug mentions"), None, None),
        ("India ceiling prices matched note", static_text("of ceiling price formulations"), None, None),
    ],
}

RELATIONSHIPS = [
    ("US spend", "drug_key", "Drug", "drug_key"),
    ("US spend", "Year", "Year", "Year"),
    ("US state spend", "drug_key", "Drug", "drug_key"),
    ("US state spend", "Year", "Year", "Year"),
    ("US state spend", "State code", "State", "State code"),
    ("Side effects", "drug_key", "Drug", "drug_key"),
    ("Side effects", "reaction_term", "Side effect", "Side effect"),
    ("Side effects by quarter", "drug_key", "Drug", "drug_key"),
    ("India essential medicines", "drug_key", "Drug", "drug_key"),
    ("India ceiling prices", "drug_key", "Drug", "drug_key"),
]


def q(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"


def indent(text: str, depth: int) -> str:
    return "\n".join(T * depth + line if line else line for line in text.splitlines())


def table_tmdl(name: str, file: str, columns: list) -> str:
    out = [f"table {q(name)}", f"{T}lineageTag: {tag(name)}", ""]
    for mname, expr, fmt, desc in MEASURES.get(name, []):
        if desc:
            out.append(f"{T}/// {desc}")
        if "\n" in expr:
            out.append(f"{T}measure {q(mname)} =")
            out.append(indent(expr, 3))
        else:
            out.append(f"{T}measure {q(mname)} = {expr}")
        if fmt:
            out.append(f"{T}{T}formatString: {fmt}")
        out.append(f"{T}{T}lineageTag: {tag(name, 'measure', mname)}")
        out.append("")
    for col, source, dtype, fmt, hidden, summarize in columns:
        out.append(f"{T}column {q(col)}")
        out.append(f"{T}{T}dataType: {dtype}")
        if fmt:
            out.append(f"{T}{T}formatString: {fmt}")
        if hidden:
            out.append(f"{T}{T}isHidden")
        out.append(f"{T}{T}lineageTag: {tag(name, col)}")
        out.append(f"{T}{T}summarizeBy: {summarize or 'none'}")
        out.append(f"{T}{T}sourceColumn: {source}")
        if (name, col) in SORT_BY:
            out.append(f"{T}{T}sortByColumn: {q(SORT_BY[(name, col)])}")
        out.append("")
    for col, expr, dtype in CALCULATED_COLUMNS.get(name, []):
        if chr(10) in expr:
            out.append(f"{T}column {q(col)} =")
            out.append(indent(expr, 3))
        else:
            out.append(f"{T}column {q(col)} = {expr}")
        out.append(f"{T}{T}dataType: {dtype}")
        out.append(f"{T}{T}lineageTag: {tag(name, col)}")
        out.append(f"{T}{T}summarizeBy: none")
        out.append("")
    out.append(f"{T}partition {q(name)} = m")
    out.append(f"{T}{T}mode: import")
    out.append(f"{T}{T}source = ServingFile(\"{file}\")")
    out.append("")
    return "\n".join(out)


def year_table() -> str:
    return f"""table Year
{T}lineageTag: {tag('Year')}

{T}column Year
{T}{T}dataType: int64
{T}{T}formatString: 0
{T}{T}lineageTag: {tag('Year', 'Year')}
{T}{T}summarizeBy: none
{T}{T}sourceColumn: Year

{T}partition Year = m
{T}{T}mode: import
{T}{T}source =
{T}{T}{T}{T}let
{T}{T}{T}{T}    Spend = ServingFile("us_spend_yearly"),
{T}{T}{T}{T}    Years = Table.Distinct(Table.SelectColumns(Spend, {{"year"}})),
{T}{T}{T}{T}    Renamed = Table.RenameColumns(Years, {{{{"year", "Year"}}}})
{T}{T}{T}{T}in
{T}{T}{T}{T}    Renamed
"""


def check_names() -> None:
    """Desktop refuses a model where a measure shares a name with a column or another measure."""
    columns = {col.lower() for _, _, cols in TABLES for col, *_ in cols} | {"year"}
    columns |= {col.lower() for cols in CALCULATED_COLUMNS.values() for col, *_ in cols}
    measures = [m[0].lower() for ms in MEASURES.values() for m in ms]
    clashes = sorted(set(measures) & columns)
    assert not clashes, f"measures named like columns: {clashes}"
    assert len(measures) == len(set(measures)), "duplicate measure names"


def main(serving_url: str = GITHUB_URL) -> None:
    check_names()
    (DEFINITION / "tables").mkdir(parents=True, exist_ok=True)
    for old in (DEFINITION / "tables").glob("*.tmdl"):
        old.unlink()
    (MODEL / "definition.pbism").write_text("""{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
  "version": "4.2",
  "settings": {}
}
""", encoding="utf-8", newline="\n")
    (MODEL / ".platform").write_text(f"""{{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
  "metadata": {{
    "type": "SemanticModel",
    "displayName": "PharmaLens"
  }},
  "config": {{
    "version": "2.0",
    "logicalId": "{tag('logicalId')}"
  }}
}}
""", encoding="utf-8", newline="\n")
    (DEFINITION / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1601\n\n", encoding="utf-8", newline="\n")
    names = [t[0] for t in TABLES] + ["Year"]
    refs = "\n".join(f"ref table {q(n)}" for n in names)
    (DEFINITION / "model.tmdl").write_text(f"""model Model
{T}culture: en-US
{T}defaultPowerBIDataSourceVersion: powerBI_V3
{T}sourceQueryCulture: en-US
{T}dataAccessOptions
{T}{T}legacyRedirects
{T}{T}returnErrorValuesAsNull

annotation __PBI_TimeIntelligenceEnabled = 0

{refs}

ref expression ServingFolder
ref expression ServingFile
""", encoding="utf-8", newline="\n")
    (DEFINITION / "expressions.tmdl").write_text(f"""/// Base URL of the Parquet files in serving/, ending in a slash: the repo on GitHub, or
/// http://localhost:8000/ while running python -m http.server in a local serving/ folder.
expression ServingFolder = "{serving_url}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
{T}lineageTag: {tag('ServingFolder')}

{T}annotation PBI_ResultType = Text

/// Reads one Parquet file from ServingFolder. Web.Contents with a fixed base and a RelativePath
/// keeps the source static, so the model can refresh in the Power BI service too.
/// Parquet.Document needs the whole file in memory, hence Binary.Buffer.
expression ServingFile =
{T}{T}(name as text) as table =>
{T}{T}let
{T}{T}    Bytes = Binary.Buffer(Web.Contents(ServingFolder, [RelativePath = name & ".parquet"]))
{T}{T}in
{T}{T}    Parquet.Document(Bytes)
{T}lineageTag: {tag('ServingFile')}

{T}annotation PBI_ResultType = Function
""", encoding="utf-8", newline="\n")
    for name, file, columns in TABLES:
        (DEFINITION / "tables" / f"{name}.tmdl").write_text(table_tmdl(name, file, columns), encoding="utf-8", newline="\n")
    (DEFINITION / "tables" / "Year.tmdl").write_text(year_table(), encoding="utf-8", newline="\n")
    rels = []
    for from_table, from_col, to_table, to_col in RELATIONSHIPS:
        rels.append(f"relationship {tag('rel', from_table, from_col)}\n"
                    f"{T}fromColumn: {q(from_table)}.{q(from_col)}\n"
                    f"{T}toColumn: {q(to_table)}.{q(to_col)}\n")
    (DEFINITION / "relationships.tmdl").write_text("\n".join(rels), encoding="utf-8", newline="\n")
    print("wrote", MODEL)


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else GITHUB_URL)
