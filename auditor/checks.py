"""Plain-code checks. They find candidates; they never decide guilt.

Each check returns Flags. A Flag groups the transactions that together look unusual
and says, in plain words, why the code pulled them.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta


@dataclass
class Flag:
    check: str
    title: str
    reason: str
    txn_ids: list
    amount: float
    context: dict = field(default_factory=dict)


def _sum(ts):
    return round(sum(t.amount for t in ts), 2)


def duplicate_payments(b, window_days=30):
    """Same vendor and amount, paid twice within a month. Same invoice number is the strong signal.
    Skips charges that recur every month at the same amount (subscriptions)."""
    out, by = [], defaultdict(list)
    for t in b.txns:
        if t.amount > 0:
            by[(t.vendor, round(t.amount, 2))].append(t)
    for (vendor, amt), ts in by.items():
        if len(ts) < 2 or amt < 500:
            continue
        if len(ts) >= 3 and all(20 <= (y.date - x.date).days <= 40 for x, y in zip(ts, ts[1:])):
            continue  # monthly subscription
        for x, y in zip(ts, ts[1:]):
            gap = (y.date - x.date).days
            same_ref = bool(x.invoice_ref) and x.invoice_ref == y.invoice_ref
            if gap <= window_days and (same_ref or gap > 0):
                out.append(Flag("duplicate_payment", f"Possible duplicate payment to {vendor}",
                                f"${amt:,.2f} paid twice, {gap} days apart" + (f", same invoice number {x.invoice_ref}" if same_ref else ", different invoice numbers"),
                                [x.txn_id, y.txn_id], amt, {"same_invoice_ref": same_ref, "days_apart": gap}))
    return out


def vendor_bank_matches_employee(b):
    """A vendor whose bank account matches an employee's, when the vendor is not that employee."""
    out = []
    by_bank = defaultdict(list)
    for name, e in b.employees.items():
        if e["bank_last4"]:
            by_bank[e["bank_last4"]].append(name)
    for vendor, v in b.vendors.items():
        for emp in by_bank.get(v["bank_last4"], []):
            if emp.lower() == vendor.lower():
                continue
            ts = [t for t in b.txns if t.vendor == vendor]
            if ts:
                approvers = sorted({t.approver for t in ts})
                out.append(Flag("vendor_employee_bank", f"{vendor} shares a bank account with an employee",
                                f"Vendor bank ending {v['bank_last4']} matches {emp} ({b.employees[emp]['role']}); "
                                f"{len(ts)} payments totaling ${_sum(ts):,.2f}; approved by {', '.join(approvers)}",
                                [t.txn_id for t in ts], _sum(ts),
                                {"employee": emp, "employee_role": b.employees[emp]["role"], "approvers": approvers,
                                 "vendor_created": v["created"]}))
    return out


def split_under_limit(b, window_days=7):
    """Several bills to one vendor within a week, each under the approval limit, adding up to more than it."""
    out, by = [], defaultdict(list)
    lim = b.approval_limit
    for t in b.txns:
        if 0 < t.amount < lim:
            by[t.vendor].append(t)
    for vendor, ts in by.items():
        i = 0
        while i < len(ts):
            group = [ts[i]]
            j = i + 1
            while j < len(ts) and (ts[j].date - ts[i].date).days <= window_days:
                group.append(ts[j]); j += 1
            big = [t for t in group if t.amount >= lim * 0.5]
            if len(big) >= 2 and _sum(big) > lim:
                out.append(Flag("split_under_limit", f"Bills to {vendor} may be split under the ${lim:,.0f} approval limit",
                                f"{len(big)} bills in {(big[-1].date - big[0].date).days + 1} day(s), each under ${lim:,.0f}, "
                                f"together ${_sum(big):,.2f}",
                                [t.txn_id for t in big], _sum(big), {"approval_limit": lim, "approvers": sorted({t.approver for t in big})}))
                i = j
            else:
                i += 1
    return out


def round_large(b, minimum=5000):
    return [Flag("round_amount", f"Large round-number payment to {t.vendor}", f"Exactly ${t.amount:,.0f}",
                 [t.txn_id], t.amount) for t in b.txns if t.amount >= minimum and t.amount % 1000 == 0]


def new_vendor_large(b, days=90, minimum=10000):
    """A vendor first set up inside the period that received a lot of money quickly."""
    out = []
    if not b.txns:
        return out
    start = b.txns[0].date
    for vendor, v in b.vendors.items():
        if not v.get("created") or v["created"] < start.isoformat():
            continue
        ts = [t for t in b.txns if t.vendor == vendor and t.amount > 0]
        if ts:
            first = ts[0].date
            early = [t for t in ts if t.date <= first + timedelta(days=days)]
            if _sum(early) >= minimum:
                out.append(Flag("new_vendor_large", f"New vendor {vendor} paid ${_sum(early):,.2f} in its first {days} days",
                                f"Vendor created {v['created']}; {len(early)} payments", [t.txn_id for t in early], _sum(early),
                                {"vendor_created": v["created"]}))
    return out


def weekend_card(b, minimum=300):
    by = defaultdict(list)
    for t in b.txns:
        if t.payment_method.lower() == "card" and t.date.weekday() >= 5 and t.amount >= minimum:
            by[t.vendor].append(t)
    return [Flag("weekend_card", f"Weekend card charges at {v}",
                 "; ".join(f"${t.amount:,.2f} on {t.date.strftime('%a %b %d')}" for t in ts),
                 [t.txn_id for t in ts], _sum(ts)) for v, ts in by.items()]


def unusual_for_vendor(b, ratio=10, minimum=500):
    """A charge far bigger than what this vendor normally gets (needs 5+ charges to know what's normal)."""
    out, by = [], defaultdict(list)
    for t in b.txns:
        if t.amount > 0:
            by[t.vendor].append(t)
    for vendor, ts in by.items():
        if len(ts) < 5:
            continue
        amts = sorted(t.amount for t in ts)
        median = amts[len(amts) // 2]
        for t in ts:
            if t.amount >= minimum and t.amount >= ratio * median:
                out.append(Flag("unusual_for_vendor", f"Unusually large charge at {vendor}",
                                f"${t.amount:,.2f} vs a typical ${median:,.2f} at this vendor", [t.txn_id], t.amount,
                                {"typical_amount": median}))
    return out


ALL_CHECKS = [duplicate_payments, vendor_bank_matches_employee, split_under_limit, round_large,
              new_vendor_large, weekend_card, unusual_for_vendor]


def run_all(b):
    flags = [f for c in ALL_CHECKS for f in c(b)]
    return merge_overlaps(flags)


def merge_overlaps(flags):
    """One case per set of transactions: if two checks flag overlapping transactions, review them together."""
    cases = []
    for f in flags:
        for c in cases:
            if set(f.txn_ids) & set(c["txn_ids"]):
                c["checks"].append(f.check); c["reasons"].append(f.reason)
                c["txn_ids"] = sorted(set(c["txn_ids"]) | set(f.txn_ids))
                c["context"].update(f.context)
                c["amount"] = max(c["amount"], f.amount)
                break
        else:
            cases.append({"title": f.title, "checks": [f.check], "reasons": [f.reason], "txn_ids": list(f.txn_ids),
                          "amount": f.amount, "context": dict(f.context)})
    for i, c in enumerate(cases, 1):
        c["case_id"] = f"C{i:02d}"
    return cases
