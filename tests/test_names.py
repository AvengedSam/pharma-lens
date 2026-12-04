"""Unit tests for the name handling and safety helpers in the ingest package."""

import argparse

import pytest

from pharma_lens.__main__ import _quarter, _years
from pharma_lens.sources.faers import _safe_member
from pharma_lens.sources.janaushadhi_sales import parse as parse_sales
from pharma_lens.sources.rxnav_names import clean_medicine, split_name


@pytest.mark.parametrize("name, expected", [
    ("Amoxicillin (A) + Clavulanic acid (B)", [["Amoxicillin"], ["Clavulanic acid"]]),
    ("Paracetamol*", [["Paracetamol"]]),
    ("Co-trimoxazole [Sulphamethoxazole (A) + Trimethoprim (B)]",
     [["Sulphamethoxazole", "sulfamethoxazole"], ["Trimethoprim"]]),
])
def test_split_name(name, expected):
    assert split_name(name, []) == expected


def test_split_name_tries_the_name_inside_brackets_but_not_an_abbreviation():
    [candidates] = split_name("Tenofovir disoproxil fumarate (TDF)", [])
    assert candidates == ["Tenofovir disoproxil fumarate (TDF)", "Tenofovir disoproxil fumarate"]


def test_split_name_tries_each_side_of_a_slash():
    [candidates] = split_name("Glycerin/glycerol", [])
    assert "Glycerin" in candidates and "glycerol" in candidates


def test_corrections_apply_before_splitting():
    assert split_name("Amoxycillin", [("Amoxycillin", "Amoxicillin")]) == [["Amoxicillin"]]


def test_clean_medicine_drops_footnote_marks():
    assert clean_medicine("Insulin*# ") == "Insulin"


@pytest.mark.parametrize("member, safe", [
    ("ASCII/DEMO24Q1.txt", True),
    ("ascii\\drug24q1.txt", True),
    ("../../etc/passwd", False),
    ("/abs/path.txt", False),
    ("", False),
])
def test_zip_members_outside_the_target_are_refused(member, safe):
    assert (_safe_member(member) is not None) == safe


def test_quarter_and_years_arguments():
    assert _quarter("2024q3") == (2024, 3)
    assert _years("2021-2023") == [2021, 2022, 2023]
    assert _years("2024") == [2024]
    with pytest.raises(argparse.ArgumentTypeError):
        _quarter("2024-3")


SALES_PAGE = """
<table><tr><td>S. No.</td><td>State / Union territory</td><td>FY 2023-24</td><td>FY 2024-25</td></tr>
<tr><td>1</td><td>Kerala</td><td>100.50</td><td>1,200.00</td></tr>
<tr><td>2</td><td>Goa</td><td>9.50</td><td>10.00</td></tr>
<tr><td></td><td>Total</td><td>110.00</td><td>1,210.00</td></tr></table>
"""


def test_sales_release_is_read_state_by_year_with_totals_flagged():
    rows = parse_sales(SALES_PAGE, stated_total=1320.0)
    assert len(rows) == 6
    assert {"state": "Kerala", "financial_year": "2024-25", "sales_crore_inr": "1200.00",
            "is_total_row": "false"} in rows
    assert sum(r["is_total_row"] == "true" for r in rows) == 2


def test_sales_release_must_add_up():
    with pytest.raises(ValueError):
        parse_sales(SALES_PAGE, stated_total=999.0)
