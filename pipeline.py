"""Read the raw exports, clean them line by line and load them into SQLite."""
import csv
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIELDS = ["order_id", "line_no", "order_time", "store_code", "product_name", "quantity", "unit_price",
          "discount_amount", "total_amount", "payment_method", "status"]
OLD_FIELDS = ["No Struk", "Baris", "Tanggal", "Kode Cabang", "Nama Produk", "Qty", "Harga", "Diskon", "Total",
              "Metode Bayar", "Status"]
PAYMENTS = {"tunai": "Cash", "kartu debit": "Debit card", "dompet digital": "E-wallet"}
MAX_SET_ASIDE = 0.01        # share of lines
MAX_FINANCE_GAP = 0.01      # share of finance sales


class ReportStopped(Exception):
    """The data is not good enough to publish. The message says why."""


def read_table(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_export(path):
    """Read either cashier format into one set of field names."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        first = f.readline()
        f.seek(0)
        rows = list(csv.reader(f, delimiter=";" if first.count(";") > first.count(",") else ","))
    old = rows[0] == OLD_FIELDS
    if not old and rows[0] != FIELDS:
        raise ReportStopped(f"{path.name} has unknown columns: {', '.join(rows[0])}")
    for number, row in enumerate(rows[1:], 2):
        if len(row) != len(FIELDS):
            raise ReportStopped(f"{path.name} row {number} has {len(row)} columns, expected {len(FIELDS)}")
        r = dict(zip(FIELDS, (v.strip() for v in row)), row=number, file=path.name)
        if old:
            for k in ("quantity", "unit_price", "discount_amount", "total_amount"):
                r[k] = r[k].replace(".", "")
        yield r


def month_before(month):
    year, number = map(int, month.split("-"))
    return f"{year - 1}-12" if number == 1 else f"{year}-{number - 1:02d}"


def when(text):
    for pattern in ("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(text, pattern)
        except ValueError:
            pass
    return None


def clean(rows, month, spellings, prices, branches):
    """Return clean lines, a log of every action and the lines that need a person."""
    good, log, aside, seen = [], Counter(), [], set()

    def hold(r, reason):
        log["set aside: " + reason] += 1
        aside.append({**r, "reason": reason})

    for r in rows:
        log["lines read"] += 1
        if r["order_id"].upper() == "TOTAL":
            log["footer row removed"] += 1
            continue
        if r["order_id"].upper().startswith("TEST"):
            log["test sale removed"] += 1
            continue
        key = (r["order_id"], r["line_no"])
        if key in seen:
            log["duplicate line removed"] += 1
            continue
        seen.add(key)
        if r["status"].lower() in ("void", "batal"):
            log["void line removed"] += 1
            continue
        stamp, branch = when(r["order_time"]), r["store_code"].upper()
        sku = spellings.get(" ".join(r["product_name"].lower().split()))
        if stamp is None or f"{stamp:%Y-%m}" != month:
            hold(r, "date outside the month")
            continue
        if branch not in branches or sku is None:
            hold(r, "unknown branch or product")
            continue
        if not r["total_amount"]:
            hold(r, "quantity and total missing" if not r["quantity"] else "total missing")
            continue
        total, discount = int(r["total_amount"]), int(r["discount_amount"] or 0)
        price = int(r["unit_price"]) if r["unit_price"] else prices[sku]
        quantity = int(r["quantity"]) if r["quantity"] else None
        rebuilt = None
        if quantity is None or quantity * price - discount != total:
            rebuilt, rest = divmod(total + discount, price)
            if rest or rebuilt < 1:
                hold(r, "amounts do not add up")
                continue
        if not r["unit_price"]:
            log["price filled from catalogue"] += 1
        if rebuilt:
            log["quantity rebuilt from total"] += 1
            quantity = rebuilt
        good.append((month, r["order_id"], int(r["line_no"]), f"{stamp:%Y-%m-%d %H:%M:%S}", branch, sku, quantity, price,
                     discount, total, PAYMENTS.get(r["payment_method"].lower(), r["payment_method"])))
    log["lines loaded"] = len(good)
    removed = sum(n for k, n in log.items() if k.endswith("removed"))
    if len(good) + removed + len(aside) != log["lines read"]:
        raise ReportStopped(f"{month}: some lines were lost during cleaning")
    return good, log, aside


def load(month, data=ROOT / "data"):
    """Load every month up to the report month. Returns the database, logs and lines set aside."""
    products = {r["sku"]: int(r["price"]) for r in read_table(data / "products.csv")}
    spellings = {r["spelling"]: r["sku"] for r in read_table(data / "product_spellings.csv")}
    branches = {r["branch"] for r in read_table(data / "branches.csv")}
    files = {p.stem.split("_")[1]: p for p in sorted((data / "raw").glob("sales_*.csv"))}
    if month not in files:
        raise ReportStopped(f"No sales file for {month}. Available: {', '.join(files)}")

    used = [m for m in files if m <= month]
    for earlier, later in zip(used, used[1:]):
        if month_before(later) != earlier:
            raise ReportStopped(f"The sales file for {month_before(later)} is missing")

    con = sqlite3.connect(":memory:")
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
    for name in ("branches", "products", "targets", "finance_recap"):
        rows = [tuple(r.values()) for r in read_table(data / f"{name}.csv")]
        con.executemany(f"INSERT INTO {name} VALUES ({','.join('?' * len(rows[0]))})", rows)
    logs, aside = {}, {}
    for m in used:
        good, logs[m], aside[m] = clean(read_export(files[m]), m, spellings, products, branches)
        con.executemany(f"INSERT INTO sales VALUES ({','.join('?' * 11)})", good)
    con.commit()
    return con, logs, aside


def query(con, name, **params):
    cursor = con.execute((ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8"), params)
    fields = [c[0] for c in cursor.description]
    return [dict(zip(fields, row)) for row in cursor]


def gate(con, logs, month):
    """Stop the report when the data fails a check."""
    share = sum(n for k, n in logs[month].items() if k.startswith("set aside")) / logs[month]["lines read"]
    if share > MAX_SET_ASIDE:
        raise ReportStopped(f"{share:.1%} of the lines need correction. The limit is {MAX_SET_ASIDE:.0%}.")
    checks = query(con, "checks", month=month)
    if not checks or checks[-1]["month"] != month:
        raise ReportStopped(f"The finance recap for {month} is missing")
    gap = abs(checks[-1]["difference"]) / checks[-1]["finance"]
    if gap > MAX_FINANCE_GAP:
        raise ReportStopped(f"Sales differ from finance by {gap:.1%}. The limit is {MAX_FINANCE_GAP:.0%}.")
    return checks
