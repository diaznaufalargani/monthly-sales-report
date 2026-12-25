"""Write the one-page PDF for people who will not open Excel."""
from reportlab.graphics.shapes import Drawing, Line, PolyLine, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from findings import headline, month_name, percent, points

NAVY, RED, GREY, LIGHT = HexColor("#1C2C5E"), HexColor("#B4442F"), HexColor("#5B6475"), HexColor("#E3E6EC")
WIDTH = A4[0] - 92
TITLE = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=NAVY)
HEAD = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=NAVY, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("b", fontName="Helvetica", fontSize=9.5, leading=13.5)
SMALL = ParagraphStyle("s", parent=BODY, fontSize=8.5, leading=11.5, textColor=GREY)


def text(d, x, y, value, size=8, colour=GREY, anchor="start", bold=False):
    d.add(String(x, y, value, fontSize=size, fillColor=colour, textAnchor=anchor, fontName="Helvetica-Bold" if bold else "Helvetica"))


def months_chart(trend, width, height=125):
    """Bars for sales, a short red line for each target."""
    d, top = Drawing(width, height), max(max(t["net_sales"], t["target"]) for t in trend) * 1.12
    step, base = width / len(trend), 16
    for i, t in enumerate(trend):
        x, w = i * step + step * 0.16, step * 0.68
        h, g = (height - base) * t["net_sales"] / top, base + (height - base) * t["target"] / top
        d.add(Rect(x, base, w, h, fillColor=NAVY, strokeColor=None))
        d.add(Line(x - 4, g, x + w + 4, g, strokeColor=RED, strokeWidth=2))
        text(d, x + w / 2, base + 6, f"{t['net_sales'] / 1e6:.1f}", 8, white, "middle", True)
        text(d, x + w / 2, 4, month_name(t["month"])[:3], 8, GREY, "middle")
    d.add(Line(0, base, width, base, strokeColor=LIGHT))
    return d


def days_chart(d_, width, height=125):
    """Units per day for the two pairs that moved most."""
    d, base, days = Drawing(width, height), 16, [int(x["day"][-2:]) for x in d_["daily"]]
    top = max((x["units"] for s in d_["driver_days"] for x in s), default=1) * 1.25
    for k, (series, pair, colour) in enumerate(zip(d_["driver_days"], d_["drivers"], (NAVY, RED))):
        units = {int(x["day"][-2:]): x["units"] for x in series}
        spots = []
        for day in days:
            spots += [(day - 1) / (len(days) - 1) * (width - 24) + 20, base + (height - base - 14) * units.get(day, 0) / top]
        d.add(PolyLine(spots, strokeColor=colour, strokeWidth=1.6))
        text(d, 20 + k * width / 2, height - 8, pair["branch"], 8.5, colour, bold=True)
    for day in (1, 8, 15, 22, days[-1]):
        text(d, (day - 1) / (len(days) - 1) * (width - 24) + 20, 4, str(day), 8, GREY, "middle")
    for level in (0, 10, 20):
        if level < top:
            y = base + (height - base - 14) * level / top
            d.add(Line(20, y, width, y, strokeColor=LIGHT, strokeWidth=0.6))
            text(d, 15, y - 3, str(level), 8, GREY, "end")
    return d


def grid(rows, widths):
    table = Table(rows, colWidths=widths, rowHeights=17)
    table.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), white), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 1), (-1, -1), 0.5, LIGHT)]))
    return table


def cards(d):
    now, before = d["now"], d["before"]
    change = lambda k: f"{now[k] / before[k] - 1:+.1%} from last month" if before else "first month"
    items = [("Net sales", f"Rp{now['net_sales'] / 1e6:.1f}M", change("net_sales")), ("Target reached", percent(now["achievement"]), f"target Rp{now['target'] / 1e6:.1f}M"),
             ("Orders", f"{now['orders']:,}", change("orders")), ("Average order", f"Rp{now['average_order']:,.0f}", change("average_order"))]
    table = Table([[Paragraph(a, SMALL) for a, _, _ in items],
                   [Paragraph(f"<font size=15 color='#1C2C5E'><b>{b}</b></font>", BODY) for _, b, _ in items],
                   [Paragraph(c, SMALL) for _, _, c in items]], colWidths=[WIDTH / 4] * 4, rowHeights=[15, 22, 15])
    table.setStyle(TableStyle([("BOX", (i, 0), (i, -1), 0.7, LIGHT) for i in range(4)] + [("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return table


def write(d, path):
    half = WIDTH / 2 - 10
    story = [Paragraph(headline(d), TITLE), Paragraph(f"Rasa Pagi, a fictional coffee chain. Monthly sales report, {month_name(d['month'])}.", SMALL),
             Spacer(1, 10), cards(d), Spacer(1, 8)] + [Paragraph(p, BODY, bulletText="•") for p in points(d)]
    left = [Paragraph("Sales in million rupiah, target in red", HEAD), months_chart(d["trend"], half)]
    right = []
    if d["drivers"]:
        same = d["drivers"][0]["product"] == d["drivers"][1]["product"]
        label = d["drivers"][0]["product"] if same else "Two largest changes"
        right = [Paragraph(f"{label}: units sold per day", HEAD), days_chart(d, half)]
    story.append(Table([[left, right]], colWidths=[WIDTH / 2] * 2, style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    rows = [["Branch", "Net sales", "Target", "Reached", "Last month", "Change"]]
    for b in d["branches"]:
        rows.append([b["branch"], f"{b['net_sales']:,}", f"{b['target']:,}", percent(b["net_sales"] / b["target"]),
                     f"{b['previous']:,}" if d["before"] else "-", f"{b['net_sales'] / b['previous'] - 1:+.1%}" if d["before"] else "-"])
    story += [Paragraph("Branches, furthest from target first (rupiah)", HEAD), grid(rows, [WIDTH * x for x in (.25, .17, .17, .12, .17, .12)])]
    if d["drivers"]:
        rows = [["Branch and product", "Last month", "This month", "Change"]]
        rows += [[f"{x['branch']}, {x['product']}", f"{x['previous']:,}", f"{x['net_sales']:,}", f"{x['change']:+,}"] for x in d["drivers"][:5]]
        story += [Paragraph("Where the change came from (rupiah)", HEAD), grid(rows, [WIDTH * x for x in (.43, .19, .19, .19)]),
                  Spacer(1, 6), Paragraph("Sales data shows where and when a change happened, not why. Ask the branch before acting on it.", SMALL)]
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=30, title=headline(d),
                      author="Diaz Naufal Argani", invariant=1).build(story)
