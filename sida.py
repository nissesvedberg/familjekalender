#!/usr/bin/env python3
"""
Ritar familjeöversikten (stående 1200 x 1600, E Ink Spectra 6) i Times-typsnitt.
Upplägg: datum + väder · Idag/Härnäst · Kommande prov/Läxor · Veckan i sju kolumner · Dagens citat.
"""
import math
import os
import re
from datetime import datetime, timedelta
from PIL import Image, ImageDraw, ImageFont

import ikoner

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
W, H = 1200, 1600
C = {"black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
     "green": (0, 255, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0)}
DAG = ["Måndag", "Tisdag", "Onsdag", "Torsdag", "Fredag", "Lördag", "Söndag"]
D3 = ["Mån", "Tis", "Ons", "Tor", "Fre", "Lör", "Sön"]
MON = ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti",
       "september", "oktober", "november", "december"]
PEOPLE, PCOL = [], {}
_IMG = [None]

# Klassiska citat från kända personer, valda från dikterochcitat.com. Byts varje dag.
QUOTES = [
    ("Livet är kort, konsten lång, tillfället flyktigt.", "Hippokrates"),
    ("Även den längsta resa börjar med ett enda steg.", "Laozi"),
    ("Det spelar ingen roll hur långsamt du går, så länge du inte stannar.", "Konfucius"),
    ("Det enda konstanta i livet är förändring.", "Herakleitos"),
    ("Vi lever livet framåt, men förstår det bakåt.", "Søren Kierkegaard"),
    ("Det som inte dödar oss gör oss starkare.", "Friedrich Nietzsche"),
    ("Den längsta resan för var och en är den inre resan.", "Dag Hammarskjöld"),
    ("Det är synd om människorna.", "August Strindberg"),
    ("Nog finns det mål och mening i vår färd, men det är vägen, som är mödan värd.", "Karin Boye"),
    ("Ge barnen kärlek, mera kärlek och ännu mera kärlek, så kommer folkvettet av sig själv.", "Astrid Lindgren"),
    ("Det är inte åren i ditt liv som räknas, utan livet i dina år.", "Abraham Lincoln"),
    ("Var den förändring du vill se i världen.", "Mahatma Gandhi"),
    ("Det verkar alltid omöjligt tills det är gjort.", "Nelson Mandela"),
    ("Framgång är att gå från misslyckande till misslyckande utan att förlora entusiasmen.", "Winston Churchill"),
    ("Jag har inte misslyckats. Jag har bara hittat tio tusen sätt som inte fungerar.", "Thomas Edison"),
    ("Politik är att vilja.", "Olof Palme"),
    ("En dag utan skratt är en förlorad dag.", "Charlie Chaplin"),
    ("Du slutar inte skratta när du blir gammal. Du blir gammal när du slutar skratta.", "George Bernard Shaw"),
    ("Det bästa sättet att uppskatta ditt jobb är att föreställa dig själv utan ett.", "Oscar Wilde"),
    ("Lathet är inget annat än vanan att vila innan du blir trött.", "Jules Renard"),
    ("Livet är som en lök: du skalar av den ett lager i taget, och ibland gråter du.", "Carl Sandburg"),
    ("Ålderdom är inte så illa när man tänker på alternativet.", "Maurice Chevalier"),
    ("Jag har aldrig gjort ett misstag i mitt liv. Jag trodde att jag gjorde det en gång, men jag hade fel.", "Charles M. Schulz"),
]


# ------------------------------------------------------------- hjälp --------
def set_people(people):
    PEOPLE[:] = people
    PCOL.clear()
    PCOL.update({p["id"]: p for p in people})


_FC = {}


def font(style, size):
    """Times-kompatibelt typsnitt (Liberation Serif): Regular, Bold, Italic, BoldItalic."""
    key = (style, size)
    if key not in _FC:
        _FC[key] = ImageFont.truetype(os.path.join(FONTS, f"LiberationSerif-{style}.ttf"), size)
    return _FC[key]


def fmt_t(v):
    n = round(v)
    return ("−" if n < 0 else "") + f"{abs(n)}°"


def start_date(e):
    return e["start"] if e["allday"] else e["start"].date()


def on_day(evts, d):
    res = [e for e in evts if e["allday"] and e["start"] <= d < e["end"]] + \
          [e for e in evts if not e["allday"] and e["start"].date() == d]
    res.sort(key=lambda e: (e["kind"] == "lov", not e["allday"],
                            e["start"].strftime("%H%M") if not e["allday"] else "", e["p"]))
    return res


def tl(d, t, f):
    return d.textlength(t, font=f)


def text_r(d, xr, y, t, f, fill=C["black"]):
    d.text((xr - tl(d, t, f), y), t, font=f, fill=fill)


def centered(d, cx, y, t, f, fill=C["black"]):
    d.text((cx - tl(d, t, f) / 2, y), t, font=f, fill=fill)


def wrap(d, text, f, width, max_lines=99):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if tl(d, t, f) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            while tl(d, w, f) > width and len(w) > 1:
                k = len(w)
                while k > 1 and tl(d, w[:k] + "-", f) > width:
                    k -= 1
                lines.append(w[:k] + "-")
                w = w[k:]
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and tl(d, last + "…", f) > width:
            last = last[:-1]
        lines[-1] = last.rstrip(" ,:") + "…"
    return lines


def fit1(d, text, f, width):
    return wrap(d, text, f, width, 1)[0] if text else ""


def dot(d, x, y, r, color):
    d.ellipse([x - r, y - r, x + r, y + r], fill=C[color],
              outline=C["black"] if color in ("yellow", "white") else None, width=2)


def mark(cx, cy, pid, h=26):
    """Personens symbol (svamp, bil, fågel, hund) centrerad på (cx, cy)."""
    p = PCOL[pid]
    return ikoner.paste(_IMG[0], p.get("icon", "svamp"), p["color"], cx, cy, h)


def tag(d, x, y, kind):
    t = {"prov": "PROV", "laxa": "LÄXA"}.get(kind)
    if not t:
        return 0
    f = font("Bold", 15)
    col = C["red"] if kind == "prov" else C["blue"]
    w = tl(d, t, f)
    d.rectangle([x, y + 4, x + w + 10, y + 25], outline=col, width=2)
    d.text((x + 5, y + 6), t, font=f, fill=col)
    return w + 18


# ------------------------------------------------------------ väder ---------
def _cloud(d, x, y):
    for box in ([x, y + 26, x + 44, y + 62], [x + 24, y + 16, x + 76, y + 62], [x + 56, y + 32, x + 92, y + 62]):
        d.ellipse(box, fill=C["white"], outline=C["black"], width=3)
    d.rectangle([x + 20, y + 44, x + 74, y + 60], fill=C["white"])
    d.line([x + 20, y + 62, x + 74, y + 62], fill=C["black"], width=3)


def weather_icon(d, x, y, kind):
    if kind in ("sun", "sun_cloud"):
        cx, cy, r = (x + 46, y + 32, 22) if kind == "sun" else (x + 40, y + 18, 18)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=C["black"], width=3, fill=C["yellow"])
        for a in range(0, 360, 45):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            d.line([cx + ca * (r + 5), cy + sa * (r + 5), cx + ca * (r + 12), cy + sa * (r + 12)],
                   fill=C["black"], width=3)
        if kind == "sun":
            return
    _cloud(d, x, y - (8 if kind in ("rain", "snow") else 0))
    if kind == "rain":
        for i in range(3):
            bx = x + 26 + i * 18
            d.line([bx, y + 64, bx - 7, y + 80], fill=C["blue"], width=4)
    elif kind == "snow":
        for i in range(3):
            fx, fy = x + 26 + i * 20, y + 72 + (6 if i == 1 else 0)
            for dx, dy in ((7, 0), (0, 7), (5, 5), (5, -5)):
                d.line([fx - dx, fy - dy, fx + dx, fy + dy], fill=C["blue"], width=2)


def flake(d, fx, fy, kind):
    if kind == "snow":
        for dx, dy in ((6, 0), (0, 6), (4, 4), (4, -4)):
            d.line([fx - dx, fy - dy, fx + dx, fy + dy], fill=C["blue"], width=2)
    elif kind == "rain":
        d.line([fx, fy - 6, fx - 4, fy + 6], fill=C["blue"], width=3)


def draw_weather(d, x, y, w, wx):
    xr = x + w
    weather_icon(d, x, y + 10, wx.get("kind", "cloud"))
    tx = x + 112
    d.text((tx, y), f"Dagens väder · {wx['place']}", font=font("Regular", 22), fill=C["black"])
    d.text((tx, y + 26), wx["text"], font=font("Bold", 34), fill=C["black"])
    d.text((tx, y + 70), wx["precip"], font=font("Regular", 22), fill=C["black"])
    text_r(d, xr, y, f"H {fmt_t(wx['high'])}  L {fmt_t(wx['low'])}", font("Bold", 22))
    text_r(d, xr, y + 26, f"Nu {fmt_t(wx['now'])}", font("Bold", 36))
    days = wx.get("days", [])
    if days:
        y2 = y + 116
        d.line([x, y2 - 8, xr, y2 - 8], fill=C["black"], width=1)
        lab = wx.get("days_label", "")
        d.text((x, y2), lab, font=font("Bold", 22), fill=C["black"])
        x0 = x + tl(d, lab, font("Bold", 22)) + 20
        cw = (xr - x0) / len(days)
        for i, (lb, lo, hi, kind, pct) in enumerate(days):
            cx = x0 + i * cw
            d.text((cx, y2), lb, font=font("Bold", 22), fill=C["red"])
            t = f"{fmt_t(lo)}/{fmt_t(hi)}"
            tx2 = cx + tl(d, lb, font("Bold", 22)) + 8
            d.text((tx2, y2), t, font=font("Regular", 22), fill=C["black"])
            if kind in ("snow", "rain"):
                fx = tx2 + tl(d, t, font("Regular", 22)) + 13
                flake(d, fx, y2 + 13, kind)
                d.text((fx + 10, y2 + 2), f"{pct}%", font=font("Regular", 19), fill=C["black"])


# ------------------------------------------------------------ sidan ---------
def render(events, wx, now, out="tavla.png", week_start=None,
           sources="Google Kalender · Familj · InfoMentor · Studybee", dinners=None):
    dinners = dinners or {}
    img = Image.new("RGB", (W, H), C["white"])
    _IMG[0] = img
    d = ImageDraw.Draw(img)
    M = 48
    today = now.date()
    ws = week_start or (today - timedelta(today.weekday()))
    real = [e for e in events if e["kind"] != "lov"]

    # ===== rubrik + väder
    d.text((M, 26), DAG[today.weekday()], font=font("Bold", 74), fill=C["black"])
    d.text((M, 104), f"{today.day} {MON[today.month-1]}", font=font("Bold", 74), fill=C["black"])
    todays = [e for e in on_day(real, today)]
    if wx:
        draw_weather(d, 620, 34, W - M - 620, wx)
    d.line([M, 238, W - M, 238], fill=C["black"], width=4)

    # ===== mitten
    top, mid_bottom, split = 258, 735, 640
    d.text((M, top), "Idag", font=font("Bold", 44), fill=C["black"])
    if dinners.get(today):
        dx = M + tl(d, "Idag", font("Bold", 44)) + 30
        lab = "Middag: "
        d.text((dx, top + 16), lab, font=font("Bold", 24), fill=C["red"])
        dx2 = dx + tl(d, lab, font("Bold", 24))
        d.text((dx2, top + 15), fit1(d, dinners[today], font("Italic", 26), split - 30 - dx2),
               font=font("Italic", 26), fill=C["black"])
    y = top + 60
    lov = [e for e in on_day(events, today) if e["kind"] == "lov"]
    if lov:
        f = font("Bold", 21)
        tw = tl(d, lov[0]["title"], f)
        d.rectangle([M, y, M + tw + 20, y + 32], fill=C["black"])
        d.text((M + 10, y + 4), lov[0]["title"], font=f, fill=C["white"])
        y += 44
    for e in todays[:4]:
        name = PCOL[e["p"]]["name"]
        fn = font("Regular", 22)
        nx = split - 30
        nw = tl(d, name, fn)
        if e["allday"]:
            d.text((M, y + 4), "Heldag", font=font("Bold", 24), fill=C["black"])
        else:
            st = e["start"].strftime("%H:%M")
            d.text((M, y), st, font=font("Bold", 30), fill=C["black"])
            if e["end"] > e["start"]:
                d.text((M + tl(d, st, font("Bold", 30)) + 4, y + 9), "–" + e["end"].strftime("%H:%M"),
                       font=font("Regular", 20), fill=C["black"])
        mark(nx - nw - 22, y + 16, e["p"], 28)
        text_r(d, nx, y + 5, name, fn)
        tx = M + 160
        avail = nx - nw - 44 - tx
        for sz in (27, 25, 23, 21):
            if tl(d, e["title"], font("Bold", sz)) <= avail:
                break
        d.text((tx, y + 1 + (27 - sz) // 2), fit1(d, e["title"], font("Bold", sz), avail), font=font("Bold", sz), fill=C["black"])
        y += 48
        d.line([M, y - 6, split - 30, y - 6], fill=C["black"], width=1)
    if not todays:
        d.text((M, y), "Inget inbokat idag.", font=font("Italic", 27), fill=C["black"])
        y += 44
    if len(todays) < 4:
        y += 18
        d.text((M, y), "Härnäst", font=font("Bold", 32), fill=C["black"])
        y += 46
        nxt = sorted([e for e in real if today < start_date(e) <= today + timedelta(7)],
                     key=lambda e: (start_date(e), "" if e["allday"] else e["start"].strftime("%H%M")))
        for e in nxt:
            if y + 34 > mid_bottom:
                break
            sd = start_date(e)
            when = f"{D3[sd.weekday()].lower()} {sd.day}/{sd.month}" + ("" if e["allday"] else " " + e["start"].strftime("%H:%M"))
            mark(M + 15, y + 13, e["p"], 26)
            d.text((M + 36, y), when, font=font("Bold", 24), fill=C["black"])
            tx = M + 36 + 188
            tx += tag(d, tx, y, e["kind"])
            d.text((tx, y), fit1(d, e["title"], font("Regular", 24), split - 30 - tx), font=font("Regular", 24), fill=C["black"])
            y += 35

    d.line([split, top + 6, split, mid_bottom], fill=C["black"], width=1)

    rx, rw = split + 30, W - M - (split + 30)
    y = top
    prov = sorted([e for e in real if e["kind"] == "prov" and today <= start_date(e) < today + timedelta(29)], key=start_date)
    lax = sorted([e for e in real if e["kind"] == "laxa" and ws <= start_date(e) <= ws + timedelta(6)],
                 key=lambda e: (start_date(e), e["p"]))
    for head, items, src, maxn in (("Kommande prov", prov, "Närmaste fyra veckorna · InfoMentor · Studybee", 6),
                                   ("Läxor i veckan", lax, "InfoMentor", 4)):
        d.text((rx, y), head, font=font("Bold", 34), fill=C["black"])
        y += 50
        if not items:
            d.text((rx, y), "Inget inlagt.", font=font("Italic", 24), fill=C["black"])
            y += 34
        for e in items[:maxn]:
            sd = start_date(e)
            mark(rx + 15, y + 13, e["p"], 26)
            d.text((rx + 36, y), f"{D3[sd.weekday()].lower()} {sd.day}/{sd.month}", font=font("Bold", 24), fill=C["black"])
            tx = rx + 36 + 100
            t = e["title"] if e["kind"] != "laxa" else re.sub(r"^Läxa[,:]?\s*", "", e["title"], flags=re.I)
            d.text((tx, y), fit1(d, t, font("Regular", 24), rx + rw - tx), font=font("Regular", 24), fill=C["black"])
            y += 34
        if len(items) > maxn:
            d.text((rx + 36, y), f"+ {len(items) - maxn} till", font=font("Bold", 21), fill=C["red"])
            y += 30
        y += 6
        d.line([rx, y, rx + rw, y], fill=C["black"], width=1)
        y += 18

    # ===== Veckan i sju kolumner (måndag till vänster)
    d.line([M, mid_bottom + 14, W - M, mid_bottom + 14], fill=C["black"], width=4)
    vy = mid_bottom + 28
    d.text((M, vy), "Veckan", font=font("Bold", 44), fill=C["black"])
    lx = W - M
    fl = font("Regular", 24)
    for p in reversed(PEOPLE):
        lx -= tl(d, p["name"], fl)
        d.text((lx, vy + 16), p["name"], font=fl, fill=C["black"])
        mark(lx - 24, vy + 28, p["id"], 32)
        lx -= 64
    quote_h = 190
    gy = vy + 66
    bottom = H - 52 - quote_h
    cw = (W - 2 * M) / 7
    d.line([M, gy, W - M, gy], fill=C["black"], width=1)
    fe, fet, fad = font("Regular", 20), font("Bold", 20), font("Bold", 20)
    lh = 23
    week_din = {i: dinners.get(ws + timedelta(i)) for i in range(7)}
    fdin = font("Italic", 19)
    din_lines = {i: wrap(d, t, fdin, cw - 20, 3) for i, t in week_din.items() if t}
    din_h = (30 + 21 * max(len(v) for v in din_lines.values())) if din_lines else 0
    ev_bottom = bottom - din_h
    for i in range(7):
        day = ws + timedelta(i)
        x = M + i * cw
        if i:
            d.line([x, gy, x, bottom], fill=C["black"], width=1)
        is_today = day == today
        if is_today:  # idag: tjock svart list ovanför kolumnen
            d.rectangle([x + 1, gy - 6, x + cw - 1, gy], fill=C["black"])
        col = C["red"] if i >= 5 else C["black"]
        d.text((x + 10, gy + 8), D3[i], font=font("Bold", 28), fill=col)
        text_r(d, x + cw - 10, gy + 14, f"{day.day}/{day.month}", font("Bold" if is_today else "Regular", 21))
        d.line([x + 6, gy + 46, x + cw - 6, gy + 46], fill=C["black"], width=1)
        all_ = on_day(events, day)
        lv = [e for e in all_ if e["kind"] == "lov"]
        items = [e for e in all_ if e["kind"] != "lov"]
        y = gy + 56
        if lv:
            for ln in wrap(d, lv[0]["title"], font("BoldItalic", 19), cw - 20, 2):
                d.text((x + 10, y), ln, font=font("BoldItalic", 19), fill=C["red"])
                y += 22
            y += 6
        inner = cw - 35
        for k, e in enumerate(items):
            txt = e["title"] if e["allday"] else f"{e['start']:%H:%M} {e['title']}"
            lines = wrap(d, txt, fad if e["allday"] else fe, inner, 4)
            need = lh * len(lines) + 8
            more = len(items) - k
            if y + need > ev_bottom - (lh if more > 1 else 0) - 4:
                d.text((x + 10, ev_bottom - lh - 4), f"+ {more} till", font=font("Bold", 19), fill=C["red"])
                break
            mark(x + 15, y + 11, e["p"], 20)
            for j, ln in enumerate(lines):
                tx = x + 29
                if j == 0 and not e["allday"]:
                    hh = ln[:5]
                    d.text((tx, y), hh, font=fet, fill=C["black"])
                    d.text((tx + tl(d, hh + " ", fet), y), ln[6:], font=fe, fill=C["black"])
                else:
                    d.text((tx, y), ln, font=fad if e["allday"] else fe, fill=C["black"])
                y += lh
            y += 8
        if i in din_lines:
            dy = ev_bottom + 4
            d.line([x + 6, ev_bottom, x + cw - 6, ev_bottom], fill=C["black"], width=1)
            d.text((x + 10, dy), "Middag", font=font("Bold", 17), fill=C["red"])
            dy += 22
            for ln in din_lines[i]:
                d.text((x + 10, dy), ln, font=fdin, fill=C["black"])
                dy += 21
    d.line([M, bottom, W - M, bottom], fill=C["black"], width=1)

    # ===== Dagens citat
    qy = bottom + 18
    centered(d, W / 2, qy, "Dagens citat", font("Bold", 24), fill=C["red"])
    qt, who = QUOTES[today.timetuple().tm_yday % len(QUOTES)]
    fq = font("Italic", 36)
    yy = qy + 38
    for ln in wrap(d, f"”{qt}”", fq, W - 2 * M - 120, 2):
        centered(d, W / 2, yy, ln, fq)
        yy += 44
    centered(d, W / 2, yy + 2, f"– {who}", font("Regular", 24))


    pal = Image.new("P", (1, 1))
    pal.putpalette(sum(C.values(), ()) + (0, 0, 0) * (256 - len(C)))
    img.quantize(palette=pal, dither=Image.Dither.NONE).save(out, optimize=True, bits=4)
    return out
