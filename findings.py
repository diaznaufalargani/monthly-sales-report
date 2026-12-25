"""Collect the numbers for one month and turn them into plain sentences."""
from calendar import monthrange
from datetime import date

from pipeline import month_before, query


def month_name(month):
    return f"{date.fromisoformat(month + '-01'):%B %Y}"


def million(value):
    return f"Rp{value / 1e6:,.1f} million"


def percent(value, digits=1):
    return f"{value:.{digits}%}"


def collect(con, logs, aside, checks, month):
    previous = month_before(month)
    both = {"month": month, "previous": previous}
    trend = query(con, "monthly", month=month)
    d = dict(month=month, previous=previous, trend=trend, now=trend[-1], before=trend[-2] if len(trend) > 1 else None,
             branches=query(con, "branches", **both), products=query(con, "products", **both), daily=query(con, "daily", month=month),
             logs=logs, aside=aside[month], check=checks[-1], checks=checks, drivers=[], driver_days=[])
    if d["before"]:
        down = d["now"]["net_sales"] < d["before"]["net_sales"]
        d["drivers"] = sorted(query(con, "drivers", **both), key=lambda r: r["change"], reverse=not down)
        d["driver_days"] = [query(con, "driver_days", month=month, branch=r["branch"], product=r["product"]) for r in d["drivers"][:2]]
    return d


def headline(d):
    now, name = d["now"], month_name(d["month"])
    end = f"{million(now['net_sales'])}, {percent(now['achievement'])} of target"
    if now["change"] is None:
        return f"{name} sales were {end}"
    return f"{name} sales {'rose' if now['change'] >= 0 else 'fell'} {percent(abs(now['change']))} to {end}"


def points(d):
    """Sentences for the front page. Each one is built from the numbers, never typed by hand."""
    out, now, before = [], d["now"], d["before"]
    if before:
        days = [monthrange(*map(int, m.split("-")))[1] for m in (d["month"], d["previous"])]
        daily = (now["net_sales"] / days[0]) / (before["net_sales"] / days[1]) - 1
        out.append(f"Per day, sales {'rose' if daily >= 0 else 'fell'} {percent(abs(daily))}. {month_name(d['month'])} has {days[0]} days "
                   f"and {month_name(d['previous'])} has {days[1]}.")
        a, b = d["drivers"][:2]
        word = "drops" if now["change"] < 0 else "increases"
        out.append(f"The two largest {word} are {a['product']} at {a['branch']} ({a['change'] / 1e6:+.1f} million) and "
                   f"{b['product']} at {b['branch']} ({b['change'] / 1e6:+.1f} million).")
    missed = [b for b in d["branches"] if b["net_sales"] < b["target"]]
    out.append(f"{len(d['branches']) - len(missed)} of {len(d['branches'])} branches reached their target." +
               (f" {missed[0]['branch']} is furthest behind at {percent(missed[0]['net_sales'] / missed[0]['target'])}." if missed else ""))
    gap = d["check"]["difference"]
    out.append(f"Sales are Rp{abs(gap):,} ({percent(abs(gap) / d['check']['finance'], 2)}) {'below' if gap < 0 else 'above'} the finance recap. "
               f"{len(d['aside'])} lines need correction at the branch.")
    return out
