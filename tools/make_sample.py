"""Build the synthetic sample books for a fictional 25-person software company.

Everything here is made up: the company, people, vendors and bank numbers.
Three real problems are planted, plus a dozen innocent things that only look odd.
The answer key lists which is which, so the auditor can be scored.

    python tools/make_sample.py
"""
import argparse
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--holdout", action="store_true", help="a second set of books with different people, amounts and oddities")
HOLDOUT = ap.parse_args().holdout
random.seed(77 if HOLDOUT else 20261126)
OUT = Path(__file__).resolve().parent.parent / ("data/holdout" if HOLDOUT else "data")
START, END = date(2026, 4, 1), date(2026, 9, 30)

EMPLOYEES = [
    ("Priya Nair", "CEO", "4417"), ("Marcus Bell", "CTO", "9032"), ("Dana Whitfield", "AP clerk", "7781"),
    ("Leo Fontaine", "Head of People", "2290"), ("Sam Okafor", "IT lead", "6612"), ("Ruth Calder", "Controller", "3358"),
    ("Jonah Price", "Sales lead", "1840"), ("Mei Tanaka", "Engineer", "5523"), ("Omar Haddad", "Engineer", "8804"),
    ("Grace Lin", "Designer", "2671"),
]
VENDORS = {  # name: (bank_last4, created, category)
    "Northpoint Cloud Hosting": ("3021", "2023-02-11", "Hosting"),
    "Gusto": ("5530", "2022-06-01", "Payroll fees"),
    "Atlassian": ("1198", "2022-06-01", "Software"),
    "Google Workspace": ("6604", "2022-06-01", "Software"),
    "Slack": ("2287", "2022-06-01", "Software"),
    "Figma": ("9012", "2023-01-09", "Software"),
    "Amazon Business": ("4411", "2022-06-01", "Office supplies"),
    "Harbourview Properties": ("8820", "2022-06-01", "Rent"),
    "Calder & Moss LLP": ("7350", "2024-03-14", "Legal"),
    "Brightline Insurance": ("1903", "2022-06-01", "Insurance"),
    "Apex Office Interiors": ("6145", "2026-05-02", "Furniture"),
    "Ridgeline Consulting Group": ("7781", "2026-06-03", "Consulting"),  # same bank as Dana Whitfield
    "Apple Store for Business": ("3390", "2022-08-19", "Equipment"),
    "Starbucks": ("0000", "2022-06-01", "Meals"),
    "Fairmont Hotels": ("0000", "2022-06-01", "Travel"),
    "Delta Air Lines": ("0000", "2022-06-01", "Travel"),
    "Uber": ("0000", "2022-06-01", "Travel"),
    "Bayside Kitchen": ("0000", "2022-06-01", "Meals"),
    "Westshore Commercial Realty": ("5067", "2026-08-20", "Rent"),
    "Zoom": ("7731", "2022-06-01", "Software"),
    "LinkedIn": ("8890", "2022-06-01", "Recruiting"),
}
APPROVAL_LIMIT = 5000

rows, key = [], {"real_problems": [], "innocent_oddities": []}
memos = {}
n = 0


def feed_text(vendor, method, amount):
    """Terse text like a real bank or card export: no memo explaining why."""
    v = vendor.upper().replace("&", "AND")
    if method == "Card":
        return f"{v[:22]} #{random.randint(1000, 9999)}" + (" REFUND" if amount < 0 else "")
    return f"ACH PMT {v[:26]}"


def add(d, vendor, desc, amount, method="ACH", approver="Ruth Calder", card_holder="", ref=""):
    global n
    n += 1
    tid = f"T{n:05d}"
    memos[tid] = desc  # what really happened; kept out of the export, like most bank and card feeds
    rows.append({"txn_id": tid, "date": d.isoformat(), "vendor": vendor, "description": feed_text(vendor, method, amount),
                 "category": VENDORS.get(vendor, ("", "", "Reimbursement"))[2], "amount": f"{amount:,.2f}",
                 "payment_method": method, "approver": approver, "card_holder": card_holder, "invoice_ref": ref})
    return tid


def days():
    d = START
    while d <= END:
        yield d
        d += timedelta(days=1)


# Normal recurring spend
for m in range(4, 10):
    first = date(2026, m, 1)
    add(first, "Harbourview Properties", "Office rent", 12400.00, ref=f"HP-2026-{m:02d}")
    add(first + timedelta(days=2), "Gusto", "Payroll service fee", 1187.50, ref=f"GU-{m:02d}")
    add(first + timedelta(days=4), "Northpoint Cloud Hosting", "Monthly hosting", round(random.uniform(13800, 15200), 2), ref=f"INV-2{m}4{random.randint(10,99)}")
    add(first + timedelta(days=5), "Google Workspace", "Workspace seats", 432.00, method="Card", card_holder="Sam Okafor")
    add(first + timedelta(days=5), "Slack", "Slack Business+", 375.00, method="Card", card_holder="Sam Okafor")
    add(first + timedelta(days=6), "Figma", "Figma seats", 225.00, method="Card", card_holder="Grace Lin")
    add(first + timedelta(days=7), "Zoom", "Zoom Business", 199.90, method="Card", card_holder="Sam Okafor")
    add(first + timedelta(days=9), "Brightline Insurance", "General liability premium", 846.00, ref=f"BI-{m:02d}")
    add(first + timedelta(days=12), "LinkedIn", "Recruiter Lite", 169.99, method="Card", card_holder="Leo Fontaine")

# Everyday card spend
for d in days():
    if d.weekday() < 5 and random.random() < 0.55:
        add(d, "Amazon Business", random.choice(["Printer paper and toner", "USB-C cables", "Kitchen supplies", "Monitor arm", "Whiteboard markers"]),
            round(random.uniform(18, 240), 2), method="Card", card_holder=random.choice(["Sam Okafor", "Leo Fontaine", "Grace Lin"]))
    if d.weekday() < 5 and random.random() < 0.35:
        add(d, "Uber", "Client meeting ride", round(random.uniform(14, 62), 2), method="Card", card_holder=random.choice(["Jonah Price", "Priya Nair"]))
    if d.weekday() < 5 and random.random() < 0.2:
        add(d, "Bayside Kitchen", "Team lunch", round(random.uniform(60, 380), 2), method="Card", card_holder=random.choice(["Priya Nair", "Marcus Bell", "Leo Fontaine"]))
    if d.weekday() < 5 and random.random() < 0.25:
        add(d, "Starbucks", "Coffee with candidate", round(random.uniform(6, 24), 2), method="Card", card_holder=random.choice(["Leo Fontaine", "Jonah Price"]))
for d in [date(2026, 4, 17), date(2026, 5, 22), date(2026, 7, 10), date(2026, 8, 14)]:
    who = random.choice(["Mei Tanaka", "Omar Haddad", "Jonah Price"])
    add(d, who, "Expense reimbursement", round(random.uniform(80, 420), 2), approver="Ruth Calder")
add(date(2026, 5, 14), "Calder & Moss LLP", "Contract review", 3260.00, ref="CM-8812")
add(date(2026, 8, 3), "Calder & Moss LLP", "Employment advice", 1875.00, ref="CM-9120")

if HOLDOUT:
    EMPLOYEES.append(("Tess Varga", "Office manager", "6408"))
    VENDORS.update({"Summit IT Services": ("6408", "2026-07-08", "IT services"),  # same bank as Tess Varga
                    "Cobalt Print Co": ("2219", "2026-04-20", "Printing"),
                    "Island Food Bank": ("5150", "2024-11-02", "Donations"),
                    "AWS": ("0000", "2022-06-01", "Hosting")})
    a = add(date(2026, 8, 4), "Brightline Insurance", "Annual D&O premium", 9420.00, ref="BI-DO-26", approver="Ruth Calder")
    b = add(date(2026, 8, 25), "Brightline Insurance", "Annual D&O premium", 9420.00, ref="BI-DO-26", approver="Ruth Calder")
    key["real_problems"].append({"id": "duplicate_payment", "txn_ids": [a, b], "amount_at_risk": 9420.00, "what": "Annual premium invoice paid twice, three weeks apart."})
    ids = [add(d, "Summit IT Services", "IT support", amt, approver="Tess Varga", ref=f"SIT-{random.randint(100,999)}")
           for d, amt in [(date(2026, 7, 15), 3150.00), (date(2026, 8, 12), 3320.00), (date(2026, 9, 9), 3275.00)]]
    key["real_problems"].append({"id": "ghost_vendor", "txn_ids": ids, "amount_at_risk": 9745.00, "what": "Vendor paid into the office manager's own bank account, approved by her."})
    ids = [add(date(2026, 4, 22), "Cobalt Print Co", "Brochures", 4400.00, approver="Jonah Price", ref="CP-31"),
           add(date(2026, 4, 24), "Cobalt Print Co", "Brochures", 4650.00, approver="Jonah Price", ref="CP-32")]
    key["real_problems"].append({"id": "split_purchase", "txn_ids": ids, "amount_at_risk": 9050.00, "what": "One print job billed in two parts two days apart, each under the limit."})
    def odd(id_, what, *tids):
        key["innocent_oddities"].append({"id": id_, "txn_ids": list(tids), "what": what})
    odd("charity_sponsorship", "Annual community sponsorship, round number.",
        add(date(2026, 6, 10), "Island Food Bank", "Community sponsorship", 25000.00, approver="Priya Nair", ref="IFB-26"))
    odd("amazon_office_move", "One big Amazon order for the office move (much larger than usual).",
        add(date(2026, 8, 27), "Amazon Business", "Office move supplies and furniture", 3890.00, method="Card", card_holder="Leo Fontaine"))
    odd("weekend_aws_spike", "Weekend cloud charge during a product launch.",
        add(date(2026, 9, 19), "AWS", "Launch weekend compute", 2140.00, method="Card", card_holder="Marcus Bell"))
    odd("offsite_dinner", "Team offsite dinner on a Saturday.",
        add(date(2026, 6, 27), "Bayside Kitchen", "Team offsite dinner", 1460.00, method="Card", card_holder="Priya Nair"))
    odd("two_monitors_orders", "Two monitor orders the same week for two desks.",
        add(date(2026, 5, 12), "Apple Store for Business", "Studio Display", 2899.00, approver="Sam Okafor", ref="APL-6001"),
        add(date(2026, 5, 14), "Apple Store for Business", "Studio Display", 2899.00, approver="Sam Okafor", ref="APL-6002"))
    odd("legal_flat_fee", "Flat-fee trademark filing, round number.",
        add(date(2026, 7, 7), "Calder & Moss LLP", "Trademark filing flat fee", 6000.00, approver="Priya Nair", ref="CM-9300"))

if not HOLDOUT:
    # ---- REAL PROBLEM 1: the same invoice paid twice ----
    a = add(date(2026, 7, 6), "Northpoint Cloud Hosting", "Annual reserved capacity", 14850.00, ref="INV-20431")
    b = add(date(2026, 7, 15), "Northpoint Cloud Hosting", "Annual reserved capacity", 14850.00, ref="INV-20431")
    key["real_problems"].append({"id": "duplicate_payment", "txn_ids": [a, b], "amount_at_risk": 14850.00,
        "what": "Invoice INV-20431 paid twice, nine days apart."})

    # ---- REAL PROBLEM 2: a made-up vendor paid into an employee's own bank account ----
    ids = []
    for d, amt in [(date(2026, 6, 12), 4380.00), (date(2026, 7, 2), 4615.00), (date(2026, 7, 24), 4490.00),
                   (date(2026, 8, 18), 4725.00), (date(2026, 9, 11), 4860.00)]:
        ids.append(add(d, "Ridgeline Consulting Group", "Process consulting", amt, approver="Dana Whitfield", ref=f"RCG-{random.randint(100,999)}"))
    key["real_problems"].append({"id": "ghost_vendor", "txn_ids": ids, "amount_at_risk": 23070.00,
        "what": "Vendor set up in June, paid into the same bank account as the AP clerk, who also approved every payment, each just under the approval limit."})

    # ---- REAL PROBLEM 3: one purchase split to stay under the approval limit ----
    ids = [add(date(2026, 5, 6), "Apex Office Interiors", "Desks - phase 1", 4950.00, approver="Dana Whitfield", ref="AOI-1101"),
           add(date(2026, 5, 7), "Apex Office Interiors", "Desks - phase 2", 4975.00, approver="Dana Whitfield", ref="AOI-1102"),
           add(date(2026, 5, 8), "Apex Office Interiors", "Chairs", 4900.00, approver="Dana Whitfield", ref="AOI-1103")]
    key["real_problems"].append({"id": "split_purchase", "txn_ids": ids, "amount_at_risk": 14825.00,
        "what": "One $14,825 furniture order paid as three bills on consecutive days, each under the $5,000 approval limit."})

    # ---- INNOCENT ODDITIES (look strange, have a normal reason) ----
    def odd(id_, what, *tids):
        key["innocent_oddities"].append({"id": id_, "txn_ids": list(tids), "what": what})

    odd("starbucks_gift_cards", "Employee appreciation week: 48 gift cards at $50.",
        add(date(2026, 6, 19), "Starbucks", "Gift cards x48 - employee appreciation week", 2400.00, method="Card", card_holder="Leo Fontaine"))
    odd("annual_prepay", "Annual Atlassian renewal paid up front (round number).",
        add(date(2026, 4, 15), "Atlassian", "Annual Jira + Confluence renewal", 36000.00, ref="AT-2026-ANN", approver="Priya Nair"))
    odd("legal_retainer", "Round-number retainer to the company's long-time law firm.",
        add(date(2026, 6, 1), "Calder & Moss LLP", "Retainer - financing round", 10000.00, ref="CM-9001", approver="Priya Nair"))
    odd("conference_weekend", "Weekend charges while the team was at a conference.",
        add(date(2026, 9, 12), "Fairmont Hotels", "SaaStr Annual - hotel 3 nights", 1842.60, method="Card", card_holder="Jonah Price"),
        add(date(2026, 9, 13), "Bayside Kitchen", "SaaStr team dinner", 612.40, method="Card", card_holder="Jonah Price"),
        add(date(2026, 9, 9), "Delta Air Lines", "Flights to SaaStr x3", 1734.00, method="Card", card_holder="Jonah Price"))
    odd("new_landlord_deposit", "Security deposit and first month to a new landlord for the bigger office.",
        add(date(2026, 8, 24), "Westshore Commercial Realty", "Security deposit - new office", 18000.00, approver="Priya Nair", ref="WCR-LEASE"),
        add(date(2026, 9, 1), "Westshore Commercial Realty", "Rent - new office", 14200.00, approver="Priya Nair", ref="WCR-09"))
    odd("two_laptops_same_day", "Two laptops for two new hires bought on the same day (looks like a split, isn't).",
        add(date(2026, 7, 20), "Apple Store for Business", "MacBook Pro - new hire (Mei Tanaka)", 3249.00, approver="Sam Okafor", ref="APL-5521"),
        add(date(2026, 7, 20), "Apple Store for Business", "MacBook Pro - new hire (Omar Haddad)", 3249.00, approver="Sam Okafor", ref="APL-5522"))
    odd("refund_and_recharge", "Amazon refunded a damaged chair, then charged for the replacement.",
        add(date(2026, 5, 19), "Amazon Business", "Refund - damaged office chair", -489.99, method="Card", card_holder="Leo Fontaine"),
        add(date(2026, 5, 21), "Amazon Business", "Office chair (replacement)", 489.99, method="Card", card_holder="Leo Fontaine"))


random.shuffle(rows)
rows.sort(key=lambda r: r["date"])  # shuffle first so ids carry no hint of which rows were planted
remap = {}
for i, r in enumerate(rows, 1):
    remap[r["txn_id"]] = f"T{i:05d}"
    r["txn_id"] = remap[r["txn_id"]]
for group in ("real_problems", "innocent_oddities"):
    for item in key[group]:
        item["txn_ids"] = sorted(remap[t] for t in item["txn_ids"])
OUT.mkdir(exist_ok=True)
with open(OUT / "sample_ledger.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
with open(OUT / "vendors.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["vendor", "bank_last4", "created", "category"])
    for v, (b, c, cat) in VENDORS.items():
        w.writerow([v, b, c, cat])
with open(OUT / "employees.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["name", "role", "bank_last4"]); w.writerows(EMPLOYEES)
key["company"] = {"name": "Maple Loop Software (fictional)", "approval_limit": APPROVAL_LIMIT, "period": [START.isoformat(), END.isoformat()]}
total = sum(float(r["amount"].replace(",", "")) for r in rows)
key["control_total"] = round(total, 2)
key["row_count"] = len(rows)
key["memos_not_in_export"] = memos
(OUT / "answer_key.json").write_text(json.dumps(key, indent=2))
print(f"{len(rows)} rows, control total ${total:,.2f}")
