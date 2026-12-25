"""Create six months of messy sales exports for a fictional coffee chain.

Every problem is planted on purpose and counted in data/truth.json, which the
report never reads. Only the tests use it.
"""
import csv
import json
import random
from calendar import monthrange
from collections import Counter
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
BRANCHES = {"SBY01": ("Darmo", "Surabaya", 22), "SBY02": ("Ketintang", "Surabaya", 25),
            "SBY03": ("Rungkut", "Surabaya", 17), "SDA01": ("Sidoarjo Kota", "Sidoarjo", 15),
            "MLG01": ("Dinoyo", "Malang", 20), "GRS01": ("Gresik Kota Baru", "Gresik", 12)}
PRODUCTS = {"KP01": ("Kopi Susu Aren", 23000, 30), "KP02": ("Americano", 20000, 13), "KP03": ("Latte", 28000, 14),
            "KP04": ("Mocha", 30000, 7), "NK01": ("Matcha Latte", 29000, 11), "NK02": ("Teh Melati", 14000, 9),
            "MK01": ("Croissant", 21000, 9), "MK02": ("Donat Gula", 12000, 7)}
SPELLINGS = {"KP01": ["Kopi Susu Aren", "KOPI SUSU AREN", "Kopi Susu  Aren", "Kopsus Aren"],
             "KP03": ["Latte", "latte", "Latte "], "MK01": ["Croissant", "Croisant"]}
LEVEL = {"2026-06": 1.00, "2026-07": 1.03, "2026-08": 1.05, "2026-09": 1.02, "2026-10": 1.08, "2026-11": 1.05}
SHORTAGE = {("2026-11", "SBY02"), ("2026-11", "MLG01")}   # best seller mostly unavailable after day 8


def dots(n):
    return f"{n:,}".replace(",", ".")


def sell(rng, month):
    """Clean order lines for one month, before any mess is added."""
    year, mm = map(int, month.split("-"))
    lines = []
    for day in range(1, monthrange(year, mm)[1] + 1):
        weekend = 1.25 if datetime(year, mm, day).weekday() >= 5 else 1.0
        for branch, (_, _, base) in BRANCHES.items():
            for n in range(1, max(3, round(rng.gauss(base * weekend * LEVEL[month], 2.5))) + 1):
                stamp = datetime(year, mm, day, rng.choice([7, 8, 8, 9, 10, 12, 13, 15, 16, 17, 19]), rng.randint(0, 59))
                receipt = f"{branch}-{stamp:%y%m%d}-{n:03d}"
                pay = rng.choices(["QRIS", "Cash", "Debit card", "E-wallet"], [46, 27, 15, 12])[0]
                status = "VOID" if rng.random() < 0.015 else "PAID"
                want = rng.choices(list(PRODUCTS), [p[2] for p in PRODUCTS.values()], k=rng.choice([1, 1, 1, 2, 2, 3]))
                line = 0
                for sku in dict.fromkeys(want):
                    if sku == "KP01" and (month, branch) in SHORTAGE and day > 8 and rng.random() < 0.85:
                        if rng.random() < 0.7:
                            continue
                        sku = "KP02"
                    line += 1
                    qty = rng.choices([1, 2, 3], [78, 18, 4])[0]
                    price = PRODUCTS[sku][1]
                    discount = round(price * qty * 0.1) if rng.random() < 0.12 else 0
                    lines.append(dict(receipt=receipt, line=line, time=stamp, branch=branch, sku=sku, qty=qty, price=price,
                                      discount=discount, total=price * qty - discount, pay=pay, status=status))
    return lines


def mess(rng, lines, month, planted):
    """Turn clean lines into export rows with planted problems."""
    out = []
    for x in lines:
        r = dict(x, product=PRODUCTS[x["sku"]][0], date=x["time"])
        paid, u = x["status"] == "PAID", rng.random()
        if u < 0.006 and paid:
            r["price"] = ""
            planted["price filled from catalogue"] += 1
        elif 0.006 <= u < 0.010 and paid:
            r["qty"] = ""
            planted["quantity rebuilt from total"] += 1
        elif 0.010 <= u < 0.012 and paid and x["qty"] < 3:
            r["qty"] = x["qty"] * 100
            planted["quantity rebuilt from total"] += 1
        elif 0.012 <= u < 0.0135 and paid:
            r["qty"] = r["total"] = ""
            planted["set aside: quantity and total missing"] += 1
            planted["_lost_sales"] += x["total"]
        elif 0.0135 <= u < 0.0145 and paid:
            r["date"] = x["time"].replace(year=2025)
            planted["set aside: date outside the month"] += 1
            planted["_lost_sales"] += x["total"]
        if x["sku"] in SPELLINGS and rng.random() < 0.12:
            r["product"] = rng.choice(SPELLINGS[x["sku"]])
        if rng.random() < 0.02:
            r["branch"] = f" {x['branch'].lower()}"
        out.append(r)
        if rng.random() < 0.008:
            out.append(dict(r))
            planted["duplicate line removed"] += 1
    for i in range(rng.randint(3, 6)):
        out.insert(rng.randrange(len(out)), dict(out[0], receipt=f"TEST-{i + 1}", line=1, qty=1, price=1, discount=0,
                                                 total=1, status="PAID", date=lines[0]["time"], branch="SBY01", product="Americano"))
        planted["test sale removed"] += 1
    return out


def export(rows, month):
    path = DATA / "raw" / f"sales_{month}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        if month < "2026-07":      # old cashier system
            w = csv.writer(f, delimiter=";", lineterminator="\n")
            w.writerow(["No Struk", "Baris", "Tanggal", "Kode Cabang", "Nama Produk", "Qty", "Harga", "Diskon", "Total", "Metode Bayar", "Status"])
            num = lambda v: v if v == "" else dots(v)
            pay = {"Cash": "Tunai", "Debit card": "Kartu debit", "E-wallet": "Dompet digital"}
            for r in rows:
                w.writerow([r["receipt"], r["line"], f"{r['date']:%d/%m/%Y %H:%M}", r["branch"], r["product"], r["qty"], num(r["price"]),
                            num(r["discount"]), num(r["total"]), pay.get(r["pay"], r["pay"]), {"PAID": "Lunas", "VOID": "Batal"}[r["status"]]])
            w.writerow(["TOTAL", "", "", "", "", "", "", "", dots(sum(r["total"] or 0 for r in rows)), "", ""])
        else:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["order_id", "line_no", "order_time", "store_code", "product_name", "quantity", "unit_price", "discount_amount",
                        "total_amount", "payment_method", "status"])
            for r in rows:
                w.writerow([r["receipt"], r["line"], f"{r['date']:%Y-%m-%d %H:%M:%S}", r["branch"], r["product"], r["qty"], r["price"],
                            r["discount"], r["total"], r["pay"], r["status"]])


def table(name, header, rows):
    with (DATA / name).open("w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([header, *rows])


def main():
    (DATA / "raw").mkdir(parents=True, exist_ok=True)
    truth, finance, targets, last = {}, [], [], {}
    for i, month in enumerate(MONTHS):
        rng = random.Random(f"rasa-pagi-{month}")
        lines, planted = sell(rng, month), Counter()
        export(mess(rng, lines, month, planted), month)
        paid = [x for x in lines if x["status"] == "PAID"]
        net = sum(x["total"] for x in paid)
        planted["void line removed"] = sum(x["status"] == "VOID" for x in lines)
        if month < "2026-07":
            planted["footer row removed"] = 1
        truth[month] = {"net_sales": net, "orders": len({x["receipt"] for x in paid}), "planted": dict(sorted(planted.items()))}
        finance.append([month, net])
        for b in BRANCHES:
            own = sum(x["total"] for x in paid if x["branch"] == b)
            targets.append([month, b, round((last.get(b, own / 1.02) * 1.02) / 100000) * 100000])
            last[b] = own
    table("branches.csv", ["branch", "name", "city"], [[k, v[0], v[1]] for k, v in BRANCHES.items()])
    table("products.csv", ["sku", "product", "price"], [[k, v[0], v[1]] for k, v in PRODUCTS.items()])
    table("product_spellings.csv", ["spelling", "sku"], sorted({(" ".join(s.lower().split()), k) for k, v in SPELLINGS.items() for s in v} | {(v[0].lower(), k) for k, v in PRODUCTS.items()}))
    table("targets.csv", ["month", "branch", "target"], targets)
    table("finance_recap.csv", ["month", "net_sales"], finance)
    (DATA / "truth.json").write_text(json.dumps(truth, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
