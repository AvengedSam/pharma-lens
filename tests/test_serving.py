"""Checks on the published Parquet files in serving/, the files Power BI and the live page read.

They run on the committed files, so CI needs no warehouse: if the dbt build wrote something
wrong and it was committed, these fail.
"""

from pathlib import Path

import duckdb
import pytest

SERVING = Path(__file__).resolve().parents[1] / "serving"
MAX_FILE_MB = 20

KEYS = {
    "drugs": ["drug_key"],
    "drug_aliases": ["alias", "drug_key"],
    "us_spend_yearly": ["drug_key", "year"],
    "us_state_spend": ["drug_key", "year", "state_code"],
    "us_states": ["state_code"],
    "side_effects": ["drug_key", "reaction_term"],
    "side_effect_terms": ["reaction_term"],
    "side_effects_quarterly": ["drug_key", "quarter_start"],
    "india_janaushadhi_sales": ["state", "financial_year"],
    "india_pharma_production": ["base_year", "month_start"],
    "match_rates": ["source", "measure"],
    "source_freshness": ["source"],
}

DRUG_FILES = ["drug_aliases", "us_spend_yearly", "us_state_spend", "side_effects",
              "side_effects_quarterly", "india_essential_medicines", "india_ceiling_prices"]


@pytest.fixture(scope="module")
def db():
    con = duckdb.connect()
    for path in SERVING.glob("*.parquet"):
        con.sql(f"create view {path.stem} as select * from read_parquet('{path.as_posix()}')")
    return con


def one(con, sql):
    return con.sql(sql).fetchall()[0]


def test_every_expected_file_is_there():
    names = {p.stem for p in SERVING.glob("*.parquet")}
    expected = set(KEYS) | set(DRUG_FILES) | {"side_effect_totals"}
    assert expected <= names, expected - names


@pytest.mark.parametrize("path", sorted(SERVING.glob("*.parquet")), ids=lambda p: p.name)
def test_files_stay_small(path):
    assert path.stat().st_size < MAX_FILE_MB * 1024 * 1024


@pytest.mark.parametrize("name, key", KEYS.items())
def test_keys_are_unique(db, name, key):
    cols = ", ".join(key)
    rows, distinct = one(db, f"select count(*), count(distinct ({cols})) from {name}")
    assert rows == distinct and rows > 0


@pytest.mark.parametrize("name", DRUG_FILES)
def test_every_drug_key_is_in_drugs(db, name):
    (missing,) = one(db, f"select count(*) from {name} where drug_key not in (select drug_key from drugs)")
    assert missing == 0


def test_under_1000_side_effect_terms_in_total(db):
    # MedDRA allows publications under 1,000 distinct terms in total
    (terms,) = one(db, "select count(*) from (select reaction_term from side_effects "
                       "union select reaction_term from side_effect_terms)")
    assert terms < 1000


def test_prr_recomputes_from_the_published_counts(db):
    # PRR = (a / drug cases) / ((side effect cases - a) / (all cases - drug cases))
    (worst,) = one(db, """
        select max(abs(s.prr - (s.cases / d.faers_cases)
                               / ((t.cases - s.cases) / (x.total_cases - d.faers_cases))))
        from side_effects s
        join drugs d using (drug_key)
        join side_effect_terms t using (reaction_term)
        cross join side_effect_totals x
        where t.cases > s.cases
    """)
    assert worst < 0.001


def test_signal_flag_follows_the_rule(db):
    (wrong,) = one(db, """
        select count(*) from side_effects
        where is_signal <> coalesce(prr >= 2 and chi_square >= 4 and cases >= 3, false)
    """)
    assert wrong == 0


def test_signals_exist_but_are_a_minority(db):
    signals, pairs = one(db, "select count(*) filter (where is_signal), count(*) from side_effects")
    assert 0 < signals < pairs / 2


@pytest.mark.parametrize("source, measure, floor", [
    ("partd", "Spending USD on drugs, all years (annual file)", 0.995),
    ("faers", "Primary suspect drug mentions", 0.99),
])
def test_names_are_almost_all_matched(db, source, measure, floor):
    rows = db.sql(f"select matched_share from match_rates where source = '{source}' and measure = '{measure}'").fetchall()
    assert len(rows) == 1, (source, measure)
    assert rows[0][0] >= floor


def test_medicaid_suppressed_share_is_a_share(db):
    (bad,) = one(db, "select count(*) from us_spend_yearly where medicaid_suppressed_share not between 0 and 1")
    assert bad == 0


def test_states_are_the_50_and_dc(db):
    (states,) = one(db, "select count(*) from us_states")
    assert states == 51
