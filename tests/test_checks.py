"""The plain-code checks must catch every planted problem and never need the AI to do it."""
import json
from pathlib import Path

import pytest

from auditor import checks, ledger
from auditor.ledger import parse_money

D = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def books():
    return ledger.load(D / "sample_ledger.csv", D / "vendors.csv", D / "employees.csv")


@pytest.fixture(scope="module")
def key():
    return json.loads((D / "answer_key.json").read_text())


def test_control_total(books, key):
    assert books.raw_rows == key["row_count"]
    assert round(books.control_total, 2) == key["control_total"]


@pytest.mark.parametrize("s,v", [("$1,234.50", 1234.5), ("(45.00)", -45.0), ("-489.99", -489.99), (" 12 ", 12.0)])
def test_parse_money(s, v):
    assert parse_money(s) == v


def test_parse_money_rejects_blank():
    with pytest.raises(ValueError):
        parse_money("  ")


def test_every_real_problem_is_flagged(books, key):
    flagged = {t for c in checks.run_all(books) for t in c["txn_ids"]}
    for p in key["real_problems"]:
        assert set(p["txn_ids"]) <= flagged, p["id"]


def test_specific_checks(books, key):
    cases = checks.run_all(books)
    by_check = {}
    for c in cases:
        for ch in c["checks"]:
            by_check.setdefault(ch, []).append(set(c["txn_ids"]))
    real = {p["id"]: set(p["txn_ids"]) for p in key["real_problems"]}
    assert any(real["duplicate_payment"] <= s for s in by_check["duplicate_payment"])
    assert any(real["ghost_vendor"] <= s for s in by_check["vendor_employee_bank"])
    assert any(real["split_purchase"] <= s for s in by_check["split_under_limit"])


def test_monthly_subscriptions_are_not_duplicates(books):
    dup_vendors = {f.title for f in checks.duplicate_payments(books)}
    assert not any("Harbourview" in t or "Gusto" in t for t in dup_vendors)


def test_refund_is_not_a_duplicate(books):
    assert not any("Amazon" in f.title for f in checks.duplicate_payments(books))


def test_reimbursed_employee_is_not_a_bank_match(books):
    assert all(f.context["employee"] != "Mei Tanaka" for f in checks.vendor_bank_matches_employee(books))
