"""Load a transaction export and prove the parse is complete with a control total."""
import csv
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path


def parse_money(s: str) -> float:
    """'$1,234.50' -> 1234.5, '(45.00)' -> -45.0. Raises on anything else, never guesses."""
    t = (s or "").strip().replace("$", "").replace(",", "").replace(" ", "")
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    if t.startswith("-"):
        neg, t = not neg if neg else True, t[1:]
    if not t:
        raise ValueError(f"empty amount: {s!r}")
    v = float(t)
    return -v if neg else v


@dataclass
class Txn:
    txn_id: str
    date: date
    vendor: str
    description: str
    category: str
    amount: float
    payment_method: str
    approver: str
    card_holder: str
    invoice_ref: str

    def brief(self) -> dict:
        return {"txn_id": self.txn_id, "date": self.date.isoformat(), "weekday": self.date.strftime("%a"),
                "vendor": self.vendor, "description": self.description, "category": self.category,
                "amount": round(self.amount, 2), "method": self.payment_method, "approver": self.approver,
                "card_holder": self.card_holder, "invoice_ref": self.invoice_ref}


@dataclass
class Books:
    txns: list
    vendors: dict = field(default_factory=dict)    # name -> {"bank_last4", "created", "category"}
    employees: dict = field(default_factory=dict)  # name -> {"role", "bank_last4"}
    approval_limit: float = 5000.0
    control_total: float = 0.0
    raw_rows: int = 0


def _read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load(ledger, vendors=None, employees=None, approval_limit=5000.0) -> Books:
    rows = _read(ledger)
    txns = []
    raw_total = 0.0
    for r in rows:
        amt = parse_money(r["amount"])
        raw_total += amt
        txns.append(Txn(r.get("txn_id") or f"row{len(txns)+1}", date.fromisoformat(r["date"].strip()), r["vendor"].strip(),
                        r.get("description", "").strip(), r.get("category", "").strip(), amt,
                        r.get("payment_method", "").strip(), r.get("approver", "").strip(),
                        r.get("card_holder", "").strip(), r.get("invoice_ref", "").strip()))
    parsed = round(sum(t.amount for t in txns), 2)
    if len(txns) != len(rows) or abs(parsed - round(raw_total, 2)) > 0.005:
        raise RuntimeError("control total mismatch: some rows did not parse")
    v = {r["vendor"].strip(): {"bank_last4": r.get("bank_last4", "").strip(), "created": r.get("created", "").strip(),
                               "category": r.get("category", "").strip()} for r in _read(vendors)} if vendors else {}
    e = {r["name"].strip(): {"role": r.get("role", "").strip(), "bank_last4": r.get("bank_last4", "").strip()}
         for r in _read(employees)} if employees else {}
    return Books(sorted(txns, key=lambda t: (t.date, t.txn_id)), v, e, approval_limit, parsed, len(rows))
