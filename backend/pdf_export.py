"""Render a finished travel plan to a downloadable PDF (reportlab).

build_travel_pdf(plan) -> bytes. It follows the website's plan page, section
by section, and copes with any field missing. Prices use "Rs" rather than the
rupee sign because the built-in PDF fonts don't have U+20B9.
"""

import re
import unicodedata
from datetime import date, timedelta
from io import BytesIO
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from tools.validation import return_fare

_SIGN = colors.HexColor("#00573a")
_STONE = colors.HexColor("#f5c400")
_INK = colors.HexColor("#1b1f1d")
_MUTED = colors.HexColor("#555f5a")
_RULE = colors.HexColor("#c9d0cc")
_OVER = colors.HexColor("#b3261e")

_PAGE_WIDTH = A4[0] - 36 * mm

_MEALS = (
    ("Breakfast", "breakfast"),
    ("Morning", "morning_activity"),
    ("Lunch", "lunch"),
    ("Afternoon", "afternoon_activity"),
    ("Dinner", "dinner"),
)


def _style(name, **kw):
    base = {"fontName": "Helvetica", "fontSize": 9.5, "leading": 13.5,
            "textColor": _INK}
    return ParagraphStyle(name, **{**base, **kw})


_S = {
    "title": _style("title", fontName="Helvetica-Bold", fontSize=22,
                    leading=26, textColor=colors.white),
    "facts": _style("facts", fontSize=10, leading=14, textColor=colors.white),
    "h2": _style("h2", fontName="Helvetica-Bold", fontSize=14, leading=18,
                 spaceBefore=14, spaceAfter=6),
    "h3": _style("h3", fontName="Helvetica-Bold", fontSize=10.5, leading=14,
                 spaceBefore=6, spaceAfter=2),
    "total": _style("total", fontName="Helvetica-Bold", fontSize=20,
                    leading=24),
    "body": _style("body"),
    "bold": _style("bold", fontName="Helvetica-Bold"),
    "note": _style("note", fontSize=8.5, leading=12, textColor=_MUTED),
    "right": _style("right", alignment=TA_RIGHT),
    "rightBold": _style("rightBold", fontName="Helvetica-Bold",
                        alignment=TA_RIGHT),
    "label": _style("label", fontSize=8.5, leading=13.5, textColor=_MUTED),
    "stone": _style("stone", fontName="Helvetica-Bold", fontSize=8,
                    leading=10, alignment=1),
    "stoneNumber": _style("stoneNumber", fontName="Helvetica-Bold",
                          fontSize=16, leading=19, alignment=1),
}


# Look-alikes for characters the built-in fonts can't draw.
_SWAPS = {"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2212": "-",
          "\u20b9": "Rs ", "\u202f": " ", "\u2009": " ", "\u200b": ""}


def _clean(text):
    """Text the built-in PDF fonts (Windows-1252) can draw, never a box."""
    out = []
    for char in str(text):
        char = _SWAPS.get(char, char)
        try:
            char.encode("cp1252")
        except UnicodeEncodeError:
            plain = unicodedata.normalize("NFKD", char)
            char = "".join(c for c in plain if c.isascii())
        out.append(char)
    return "".join(out)


def _p(text, style="body"):
    return Paragraph(escape(_clean(text)), _S[style])


def _rs(amount):
    """Rs 1,23,456: Indian digit grouping."""
    try:
        digits = str(abs(int(amount)))
    except (TypeError, ValueError):
        return "-"
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "Rs " + ",".join(([head] if head else []) + groups + [tail])


def _count(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def _sentence(text):
    text = str(text)
    return text[:1].upper() + text[1:]


def trip_title(trip):
    trip = trip or {}
    if not trip.get("destination"):
        return "Your trip"
    if trip.get("days"):
        return f"{_count(trip['days'], 'day')} in {trip['destination']}"
    return f"Trip to {trip['destination']}"


def pdf_filename(plan):
    """travel-plan-5-days-in-bali.pdf: safe in a Content-Disposition header."""
    title = trip_title((plan or {}).get("extracted_requirements"))
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60]
    return f"travel-plan-{slug}.pdf" if slug else "travel-plan.pdf"


def _day(when):
    return f"{when.day} {when:%B %Y}"


def _dates(trip):
    try:
        leave = date.fromisoformat(trip.get("depart_date") or "")
        back = leave + timedelta(max(int(trip.get("days") or 1), 1) - 1)
    except (TypeError, ValueError):
        return ""
    return f"{_day(leave)} to {_day(back)}" if back > leave else (
        f"Leaving {_day(leave)}")


def _facts(trip):
    return [f for f in (
        trip.get("origin") and f"From {trip['origin']}",
        _dates(trip),
        trip.get("travelers") and _count(trip["travelers"], "traveller"),
        trip.get("budget") and f"{_rs(trip['budget'])} budget",
        trip.get("food_preference")
        and f"{_sentence(trip['food_preference'])} food",
        *(_sentence(i) for i in trip.get("interests") or []),
    ) if f]


def _table(rows, widths, style=()):
    table = Table(rows, colWidths=widths, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        *style,
    ]))
    return table


def _rows_with_rules(rows, widths):
    return _table(rows, widths, [
        ("LINEABOVE", (0, 0), (-1, -1), 0.5, _RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ])


def _sign(trip):
    facts = "&nbsp;&nbsp;&nbsp;".join(escape(_clean(f)) for f in _facts(trip))
    cells = [[_p(trip_title(trip), "title")]]
    if facts:
        cells.append([Paragraph(facts, _S["facts"])])
    return _table(cells, [_PAGE_WIDTH], [
        ("BACKGROUND", (0, 0), (-1, -1), _SIGN),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (0, 0), 12),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
        ("BOX", (0, 0), (-1, -1), 2, colors.white),
    ])


def _costs(budget):
    story = [_p("Cost", "h2")]
    total = (budget or {}).get("estimated_trip_cost")
    if not total:
        return story + [_p("We couldn't estimate the cost of this trip.")]

    story += [_p(_rs(total), "total"),
              _p("estimated for the whole trip", "note")]
    limit = budget.get("user_budget") or 0
    if limit:
        left = limit - total
        word = "under" if left >= 0 else "over"
        story.append(Paragraph(
            f"{_rs(left)} {word} your {_rs(limit)} budget",
            _style("status", fontName="Helvetica-Bold",
                   textColor=_SIGN if left >= 0 else _OVER,
                   spaceBefore=4)))

    lines = [(label, budget.get(key)) for label, key in (
        ("Flights", "flight_cost"), ("Hotel", "hotel_cost"),
        ("Food", "food_cost"), ("Local transport", "transport_cost"),
        ("Activities", "activities_cost"),
    ) if budget.get(key)]
    if lines:
        story += [Spacer(1, 6), _rows_with_rules(
            [[_p(label), _p(_rs(amount), "right")] for label, amount in lines],
            [_PAGE_WIDTH * 0.7, _PAGE_WIDTH * 0.3])]
    if budget.get("budget_reason"):
        story += [Spacer(1, 4), _p(budget["budget_reason"], "note")]
    tips = budget.get("optimization_suggestions") or []
    if tips:
        story += [_p("Ways to spend less", "h3")] + _bullets(tips)
    return story


def _days(itinerary):
    story = [_p("Day by day", "h2")]
    days = [d for d in itinerary or [] if isinstance(d, dict)]
    if not days:
        return story + [_p("We couldn't draft the days for this trip.")]

    for index, day in enumerate(days):
        rows = [[_p(label, "label"), _p(day[key])]
                for label, key in _MEALS if day.get(key)]
        if not rows:
            continue
        stone = _table(
            [[_p("Day", "stone")],
             [_p(day.get("day") or index + 1, "stoneNumber")]],
            [14 * mm],
            [("BACKGROUND", (0, 0), (0, 0), _STONE),
             ("BOX", (0, 0), (-1, -1), 1, _INK),
             ("LEFTPADDING", (0, 0), (-1, -1), 0),
             ("RIGHTPADDING", (0, 0), (-1, -1), 0),
             ("TOPPADDING", (0, 0), (-1, -1), 2),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 3)])
        activities = _table(rows, [22 * mm, _PAGE_WIDTH - 42 * mm])
        story.append(KeepTogether([
            _table([[stone, activities]], [20 * mm, _PAGE_WIDTH - 20 * mm]),
            Spacer(1, 8),
        ]))
    return story


def _flights(flights, origin, destination):
    story = [_p("Flights", "h2")]
    if not flights:
        return story + [_p("We didn't find any flights. Try an airline or "
                           "booking site.")]
    story.append(_p("Rough fares for one adult, going and coming back, "
                    "not live offers. "
                    "Check the airline for times and the current fare.",
                    "note"))
    rows = []
    for f in flights[:5]:
        route = " to ".join(x for x in (
            f.get("departure") or origin, f.get("arrival") or destination) if x)
        price = return_fare(f)
        rows.append([
            [_p(f.get("airline") or "Airline", "bold"), _p(route, "note")],
            [_p(_rs(price) if price else "Price not found", "rightBold")]
            + ([_p("AI estimate", "right")]
               if price and f.get("price_estimated") else []),
        ])
    return story + [Spacer(1, 4), _rows_with_rules(
        rows, [_PAGE_WIDTH * 0.7, _PAGE_WIDTH * 0.3])]


def _hotels(hotels):
    story = [_p("Hotels", "h2")]
    if not hotels:
        return story + [_p("We didn't find any hotels. Try a booking site.")]
    story.append(_p("Rough prices from a web search. We haven't checked "
                    "whether rooms are free.", "note"))
    rows = []
    for h in hotels[:5]:
        details = " · ".join(str(x) for x in (
            h.get("location"),
            h.get("rating") and f"Rated {h['rating']} out of 5"
            + (" (AI estimate)" if h.get("rating_estimated") else "")) if x)
        price = h.get("price_per_night")
        rows.append([
            [_p(h.get("hotel_name") or "Hotel", "bold"), _p(details, "note")],
            [_p(f"{_rs(price)} a night" if price else "Price not found",
                "rightBold")]
            + ([_p("AI estimate", "right")]
               if price and h.get("price_estimated") else []),
        ])
    return story + [Spacer(1, 4), _rows_with_rules(
        rows, [_PAGE_WIDTH * 0.7, _PAGE_WIDTH * 0.3])]


def _weather_words(weather):
    """What kind of weather this is, as on the website: a label and a note."""
    place = weather.get("place") or "your destination"
    kind = weather.get("kind")
    try:
        start, end = (date.fromisoformat(weather.get(k) or "")
                      for k in ("start", "end"))
        when = (_day(start) if start == end
                else f"{_day(start)} to {_day(end)}")
    except (TypeError, ValueError):
        when = "your dates"
    if kind == "forecast":
        return "Weather forecast", (
            f"For {place}, {when}. Forecasts change, so check again before "
            "you pack. Weather data by Open-Meteo.com.")
    if kind == "usual":
        return "Usual weather", (
            f"What {place} was like around {re.sub(r' [0-9]{4}', '', when)} in the last "
            f"{weather.get('years') or 5} years. It's too early for a "
            "forecast. Weather data by Open-Meteo.com.")
    if kind == "estimate":
        return "Usual weather", (
            f"An AI estimate for {place}. Check a forecast before you pack.")
    return "Weather today", (
        "This is today's weather, not a forecast for your dates.")


def _before_you_go(visa, weather):
    story = [_p("Before you go", "h2")]
    if not visa and not weather:
        return story + [_p("We couldn't check visa rules or weather for this "
                           "trip.")]
    if visa:
        needed = visa.get("visa_required")
        answer = ("Needed" if needed else "Not needed") \
            if isinstance(needed, bool) else "Not sure"
        if needed and visa.get("visa_type"):
            answer += f": {visa['visa_type']}"
        story += [_p("Visa", "label"), _p(answer, "bold")]
        if visa.get("remarks"):
            story.append(_p(visa["remarks"]))
        story.append(Spacer(1, 6))
    if weather:
        # "26.11°C" reads better as "26°C", as on the website.
        temperature = re.sub(
            r"-?\d+\.\d+", lambda m: str(round(float(m.group()))),
            str(weather.get("temperature") or ""))
        now = ", ".join(_sentence(x) for x in (
            temperature, weather.get("condition")) if x)
        label, note = _weather_words(weather)
        story += [_p(label, "label"), _p(now or "-", "bold")]
        if weather.get("travel_advice"):
            story.append(_p(weather["travel_advice"]))
        story.append(_p(note, "note"))
    return story


def _bullets(items):
    return [Paragraph(escape(_clean(i)), _S["body"], bulletText="•")
            for i in items if i]


def _review(critic):
    weak = (critic or {}).get("weaknesses") or []
    tips = (critic or {}).get("recommendations") or []
    if not weak and not tips:
        return []
    story = [_p("Our reviewer's notes", "h2")]
    if weak:
        story += [_p("Weak points", "h3")] + _bullets(weak)
    if tips:
        story += [_p("Suggestions", "h3")] + _bullets(tips)
    return story


def _offers(offers):
    offers = [o for o in offers or [] if isinstance(o, dict) and o.get("url")]
    if not offers:
        return []
    story = [_p("Offers we found", "h2"), _p(
        "We found these on the web and couldn't confirm them. Check each "
        "offer on the site before you rely on it.", "note"), Spacer(1, 4)]
    rows = []
    for o in offers[:4]:
        details = " · ".join(x for x in (
            o.get("coupon") and f"Code {o['coupon']}",
            o.get("expiry") and f"Ends {o['expiry']}",
            urlparse(o["url"]).netloc.removeprefix("www."),
        ) if x)
        name = " – ".join(x for x in (o.get("platform"), o.get("title")) if x)
        rows.append([[_p(name or "Offer", "bold"), _p(details, "note")]])
    return story + [_rows_with_rules(rows, [_PAGE_WIDTH])]


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(_MUTED)
    canvas.drawString(
        18 * mm, 10 * mm,
        "AI Travel Company · Prices are rough estimates from web searches. "
        "Nothing has been booked. Rates By Exchange Rate API.")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_travel_pdf(plan):
    plan = plan or {}
    trip = plan.get("extracted_requirements") or {}
    story = [_sign(trip)]
    story += _costs(plan.get("budget_report"))
    story += _days(plan.get("itinerary"))
    story += _flights(plan.get("flight_options"), trip.get("origin"),
                      trip.get("destination"))
    story += _hotels(plan.get("hotel_options"))
    story += _before_you_go(plan.get("visa_report"),
                            plan.get("weather_report"))
    story += _review(plan.get("critic_report"))
    story += _offers((plan.get("deals_report") or {}).get("offers"))

    buf = BytesIO()
    SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=18 * mm,
        title=f"Travel plan: {trip_title(trip)}",
        author="AI Travel Company",
    ).build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
