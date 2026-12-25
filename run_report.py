"""Build the monthly report: python run_report.py 2026-11"""
import argparse
import re
import sys
from pathlib import Path

import excel_report
import pdf_report
from findings import collect, headline, points
from pipeline import ROOT, ReportStopped, gate, load

LINES = """SELECT s.order_id, s.line_no, s.order_time, b.name, p.product, s.quantity, s.price, s.discount, s.net_sales, s.payment
           FROM sales s JOIN branches b USING (branch) JOIN products p USING (sku) WHERE s.month = ? ORDER BY s.order_time, s.order_id, s.line_no"""


def build(month, data=ROOT / "data", out=ROOT / "output"):
    con, logs, aside = load(month, Path(data))
    try:
        checks = gate(con, logs, month)
        d = collect(con, logs, aside, checks, month)
        lines = [list(r) for r in con.execute(LINES, (month,))]
    finally:
        con.close()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files = [out / f"sales-report-{month}.xlsx", out / f"sales-report-{month}.pdf"]
    excel_report.write(d, lines, files[0])
    pdf_report.write(d, files[1])
    return d, files


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the monthly sales report")
    parser.add_argument("month", help="for example 2026-11")
    parser.add_argument("--data", default=ROOT / "data")
    parser.add_argument("--out", default=ROOT / "output")
    a = parser.parse_args(argv)
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", a.month):
        parser.error("write the month as YYYY-MM")
    try:
        d, files = build(a.month, a.data, a.out)
    except ReportStopped as problem:
        print(f"Report not created. {problem}", file=sys.stderr)
        return 1
    print(headline(d), *(f"- {p}" for p in points(d)), "", *(f"Saved {f}" for f in files), sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
