"""The generator writes down every problem it plants. These tests check that the report finds them all."""
import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import generate_data  # noqa: E402
from findings import headline, points  # noqa: E402
from pipeline import ReportStopped, clean, gate, load, query  # noqa: E402
from run_report import build  # noqa: E402

DATA, LAST = ROOT / "data", "2026-11"
TRUTH = json.loads((DATA / "truth.json").read_text(encoding="utf-8"))


class Cleaning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con, cls.logs, cls.aside = load(LAST)
        cls.addClassCleanup(cls.con.close)

    def test_every_planted_problem_is_found(self):
        for month, t in TRUTH.items():
            for problem, count in t["planted"].items():
                if not problem.startswith("_"):
                    self.assertEqual(self.logs[month][problem], count, (month, problem))

    def test_nothing_else_is_changed(self):
        for month, log in self.logs.items():
            self.assertEqual(set(log) - {"lines read", "lines loaded"}, {k for k in TRUTH[month]["planted"] if k[0] != "_"})

    def test_gap_to_finance_is_only_the_lines_set_aside(self):
        for row in query(self.con, "checks", month=LAST):
            self.assertEqual(-row["difference"], TRUTH[row["month"]]["planted"]["_lost_sales"])
            self.assertEqual(row["finance"], TRUTH[row["month"]]["net_sales"])

    def test_generator_gives_the_same_files(self):
        with tempfile.TemporaryDirectory() as folder:
            old, generate_data.DATA = generate_data.DATA, Path(folder)
            try:
                generate_data.main()
            finally:
                generate_data.DATA = old
            for made in Path(folder).rglob("*.*"):
                kept = DATA / made.relative_to(folder)
                self.assertEqual(made.read_bytes().replace(b"\r\n", b"\n"), kept.read_bytes().replace(b"\r\n", b"\n"), made.name)

    def test_unreadable_amounts_are_set_aside(self):
        row = dict(order_id="A", line_no="1", order_time="2026-11-01 08:00:00", store_code="X", product_name="Latte", quantity="2",
                   unit_price="28000", discount_amount="0", total_amount="50000", payment_method="QRIS", status="PAID")
        good, _, aside = clean([row], LAST, {"latte": "KP03"}, {"KP03": 28000}, {"X"})
        self.assertEqual((good, aside[0]["reason"]), ([], "amounts do not add up"))


class Queries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con, _, _ = load(LAST)
        cls.addClassCleanup(cls.con.close)
        cls.both = {"month": LAST, "previous": "2026-10"}
        cls.total = cls.con.execute("SELECT SUM(net_sales) FROM sales WHERE month = ?", (LAST,)).fetchone()[0]

    def test_every_view_adds_up_to_the_same_total(self):
        self.assertEqual(query(self.con, "monthly", month=LAST)[-1]["net_sales"], self.total)
        self.assertEqual(sum(r["net_sales"] for r in query(self.con, "daily", month=LAST)), self.total)
        for name in ("branches", "products", "drivers"):
            self.assertEqual(sum(r["net_sales"] for r in query(self.con, name, **self.both)), self.total, name)

    def test_target_is_not_repeated_per_sale(self):
        with open(DATA / "targets.csv", encoding="utf-8") as f:
            target = sum(int(r["target"]) for r in csv.DictReader(f) if r["month"] == LAST)
        self.assertEqual(query(self.con, "monthly", month=LAST)[-1]["target"], target)

    def test_branches_start_with_the_one_furthest_from_target(self):
        reached = [r["net_sales"] / r["target"] for r in query(self.con, "branches", **self.both)]
        self.assertEqual(reached, sorted(reached))


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.d, cls.files = build(LAST, out=cls.folder.name)
        cls.book = load_workbook(cls.files[0])

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_planted_shortage_is_the_main_finding(self):
        top = {(r["branch"], r["product"]) for r in self.d["drivers"][:2]}
        self.assertEqual(top, {("Ketintang", "Kopi Susu Aren"), ("Dinoyo", "Kopi Susu Aren")})
        self.assertIn("Ketintang is furthest behind", " ".join(points(self.d)))

    def test_workbook_adds_up(self):
        lines = list(self.book["Sales"].iter_rows(min_row=2, values_only=True))
        self.assertEqual(sum(r[8] for r in lines), self.d["now"]["net_sales"])
        for b in self.d["branches"]:
            self.assertEqual(sum(r[8] for r in lines if r[3] == b["branch"]), b["net_sales"])
        self.assertTrue(all(str(self.book["Branches"].cell(r, 3).value).startswith("=SUMIFS") for r in range(2, 8)))

    def test_workbook_uses_arial(self):
        fonts = {c.font.name for ws in self.book for row in ws.iter_rows(max_row=40) for c in row if c.value is not None}
        self.assertEqual(fonts, {"Arial"})

    def test_first_month_has_no_comparison(self):
        d, _ = build("2026-06", out=self.folder.name)
        self.assertNotIn("fell", headline(d))


class Gate(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.data = Path(self.folder.name) / "data"
        shutil.copytree(DATA, self.data)

    def stopped(self, message):
        with self.assertRaisesRegex(ReportStopped, message):
            con, logs, _ = load(LAST, self.data)
            self.addCleanup(con.close)
            gate(con, logs, LAST)

    def test_stops_when_finance_disagrees(self):
        p = self.data / "finance_recap.csv"
        p.write_text(p.read_text(encoding="utf-8").replace("2026-11,", "2026-11,1"), encoding="utf-8")
        self.stopped("differ from finance")

    def test_stops_when_a_month_is_missing(self):
        (self.data / "raw" / "sales_2026-09.csv").unlink()
        self.stopped("2026-09 is missing")

    def test_stops_when_columns_change(self):
        p = self.data / "raw" / f"sales_{LAST}.csv"
        p.write_text(p.read_text(encoding="utf-8").replace("quantity", "jumlah", 1), encoding="utf-8")
        self.stopped("unknown columns")

    def test_stops_when_too_many_lines_need_correction(self):
        p = self.data / "raw" / f"sales_{LAST}.csv"
        p.write_text(p.read_text(encoding="utf-8").replace("Latte", "Something new"), encoding="utf-8")
        self.stopped("need correction")


if __name__ == "__main__":
    unittest.main()
