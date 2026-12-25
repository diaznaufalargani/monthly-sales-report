"""Write the Excel workbook. Totals and ratios are formulas, so a reader can trace them."""
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.marker import Marker
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as letter

from findings import headline, month_name, points

NAVY, RED = "1C2C5E", "B4442F"
RP, PCT, NUM = '"Rp"#,##0', "0.0%", "#,##0"
LINE = Border(bottom=Side(style="thin", color="E3E6EC"))


def put(ws, row, header, rows, formats, widths, total=None):
    """Write a table and return the first and last data row."""
    for c, text in enumerate(header, 1):
        cell = ws.cell(row, c, text)
        cell.font, cell.fill = Font(name="Arial", size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="left" if formats[c - 1] is None else "right", vertical="center", wrap_text=True)
    first, last = row + 1, row + len(rows)
    for r, values in enumerate(rows + ([total] if total else []), first):
        for c, value in enumerate(values, 1):
            cell = ws.cell(r, c, value)
            cell.font, cell.border = Font(name="Arial", size=10, bold=r > last), LINE
            if formats[c - 1]:
                cell.number_format = formats[c - 1]
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[letter(c)].width = max(w, ws.column_dimensions[letter(c)].width if row > 1 else 0)
    return first, last


def sheet(wb, title, freeze="A2"):
    ws = wb.create_sheet(title)
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = freeze
    return ws


def bar(ws, anchor, title, first, last, label_col, value_col, target_col=None):
    """Bars for sales and a red dash for each target."""
    chart = BarChart()
    chart.type, chart.title, chart.height, chart.width, chart.gapWidth = "col", title, 8.5, 18, 60
    chart.varyColors = False
    chart.add_data(Reference(ws, min_col=value_col, min_row=first - 1, max_row=last), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=label_col, min_row=first, max_row=last))
    chart.series[0].graphicalProperties.solidFill = NAVY
    chart.x_axis.delete = chart.y_axis.delete = False
    chart.y_axis.numFmt, chart.y_axis.scaling.min = '#,##0,,"M"', 0
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E3E6EC"))
    if target_col:
        line = LineChart()
        line.add_data(Reference(ws, min_col=target_col, min_row=first - 1, max_row=last), titles_from_data=True)
        target = line.series[0]
        target.smooth, target.graphicalProperties.line.noFill = False, True
        target.marker = Marker("dash", 16, GraphicalProperties(solidFill=RED, ln=LineProperties(solidFill=RED)))
        chart += line
        chart.legend.position, chart.legend.overlay = "t", False
    else:
        chart.legend = None
    chart.title.overlay = False
    return chart, anchor


def write(d, lines, path):
    wb = Workbook()
    front = wb.active
    front.title = "Summary"
    front.sheet_view.showGridLines = False

    # Clean lines first: the other sheets add them up.
    ws = sheet(wb, "Sales")
    n = len(lines) + 1
    put(ws, 1, ["Order", "Line", "Time", "Branch", "Product", "Quantity", "Price", "Discount", "Net sales", "Payment"], lines,
        [None, NUM, None, None, None, NUM, RP, RP, RP, None], [20, 7, 20, 18, 18, 10, 12, 12, 13, 14])
    ws.auto_filter.ref = f"A1:J{n}"

    trend = sheet(wb, "Trend")
    rows = [[t["month"], t["net_sales"], t["target"], f"=B{r}/C{r}", t["orders"], f"=B{r}/E{r}", f"=B{r}/B{r - 1}-1" if r > 2 else None]
            for r, t in enumerate(d["trend"], 2)]
    rows[-1][1] = f"=SUM(Sales!I2:I{n})"
    a, z = put(trend, 1, ["Month", "Net sales", "Target", "Achievement", "Orders", "Average order", "Change"], rows,
               [None, RP, RP, PCT, NUM, RP, PCT], [12, 18, 18, 13, 10, 15, 11])

    branch = sheet(wb, "Branches")
    rows = [[b["branch"], b["city"], f"=SUMIFS(Sales!$I$2:$I${n},Sales!$D$2:$D${n},A{r})", b["target"], f"=C{r}/D{r}", f"=C{r}-D{r}",
             b["previous"] if d["before"] else None, f"=C{r}/G{r}-1" if d["before"] else None, b["orders"]]
            for r, b in enumerate(d["branches"], 2)]
    e = len(rows) + 1
    t = e + 1
    put(branch, 1, ["Branch", "City", "Net sales", "Target", "Achievement", "Gap to target", "Last month", "Change", "Orders"], rows,
        [None, None, RP, RP, PCT, NUM, RP, PCT, NUM], [20, 12, 16, 16, 13, 15, 16, 10, 10],
        ["Total", None, f"=SUM(C2:C{e})", f"=SUM(D2:D{e})", f"=C{t}/D{t}", f"=C{t}-D{t}", f"=SUM(G2:G{e})" if d["before"] else None,
         f"=C{t}/G{t}-1" if d["before"] else None, f"=SUM(I2:I{e})"])
    branch.add_chart(*bar(branch, f"A{t + 2}", "Net sales and target by branch", 2, e, 1, 3, target_col=4))

    product = sheet(wb, "Products")
    rows = [[p["product"], f"=SUMIFS(Sales!$F$2:$F${n},Sales!$E$2:$E${n},A{r})", p["previous_units"] if d["before"] else None,
             f"=SUMIFS(Sales!$I$2:$I${n},Sales!$E$2:$E${n},A{r})", p["previous"] if d["before"] else None,
             f"=D{r}-E{r}" if d["before"] else None, f"=D{r}/D${len(d['products']) + 2}"] for r, p in enumerate(d["products"], 2)]
    e = len(rows) + 1
    put(product, 1, ["Product", "Units", "Units last month", "Net sales", "Net sales last month", "Change", "Share of sales"], rows,
        [None, NUM, NUM, RP, RP, NUM, PCT], [20, 10, 12, 16, 16, 14, 12],
        ["Total", *(f"=SUM({c}2:{c}{e})" if d["before"] or c in "BDG" else None for c in "BCDEFG")])
    product.add_chart(*bar(product, f"A{e + 3}", "Net sales by product", 2, e, 1, 4))

    if d["drivers"]:
        ws = sheet(wb, "Drivers")
        put(ws, 1, ["Branch", "Product", "Net sales", "Last month", "Change"],
            [[x["branch"], x["product"], x["net_sales"], x["previous"], f"=C{r}-D{r}"] for r, x in enumerate(d["drivers"], 2)],
            [None, None, RP, RP, NUM], [20, 20, 16, 16, 15])

    ws = sheet(wb, "Data checks")
    log = d["logs"][d["month"]]
    order = ["lines read", *sorted(k for k in log if k not in ("lines read", "lines loaded")), "lines loaded"]
    _, z2 = put(ws, 1, ["What happened to the lines", "Lines"], [[k.capitalize(), log[k]] for k in order], [None, NUM], [42, 18])
    put(ws, z2 + 3, ["Month", "Loaded", "Finance recap", "Difference", "Difference %"],
        [[c["month"], c["loaded"], c["finance"], f"=B{r}-C{r}", f"=D{r}/C{r}"] for r, c in enumerate(d["checks"], z2 + 4)],
        [None, RP, RP, NUM, "0.00%"], [42, 18, 18, 14, 14])

    ws = sheet(wb, "To correct")
    put(ws, 1, ["File", "Row", "Order", "Time in file", "Branch", "Product", "Quantity", "Total", "Reason"],
        [[x["file"], x["row"], x["order_id"], x["order_time"], x["store_code"], x["product_name"], x["quantity"] or "empty",
          x["total_amount"] or "empty", x["reason"]] for x in d["aside"]],
        [None, NUM, None, None, None, None, None, None, None], [20, 8, 20, 20, 10, 18, 10, 12, 30])

    front["A1"], front["A2"] = headline(d), f"Rasa Pagi, a fictional coffee chain. Monthly sales report, {month_name(d['month'])}."
    front["A1"].font, front["A2"].font = Font(name="Arial", size=15, bold=True, color=NAVY), Font(name="Arial", size=10, color="5B6475")
    before = z - 1 if d["before"] else None
    kpis = [[label, f"=Trend!{c}{z}", f"=Trend!{c}{before}" if before else None, f"=B{r}/C{r}-1" if before else None]
            for r, (label, c) in enumerate([("Net sales", "B"), ("Target", "C"), ("Orders", "E"), ("Average order", "F")], 5)]
    put(front, 4, ["Measure", "This month", "Last month", "Change"], kpis, [None, RP, RP, PCT], [24, 20, 20, 14])
    for c in "BC":
        front[f"{c}7"].number_format = NUM
    for r, text in enumerate(points(d), 10):
        front.cell(r, 1, text).font = Font(name="Arial", size=10)
    front.add_chart(*bar(trend, "A15", "Net sales and target by month", a, z, 1, 2, target_col=3))

    wb._sheets = [wb[s] for s in ("Summary", "Trend", "Branches", "Products", "Drivers", "Data checks", "To correct", "Sales") if s in wb.sheetnames]
    for ws in wb:
        ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.properties.creator, wb.properties.title = "Diaz Naufal Argani", headline(d)
    wb.save(path)
