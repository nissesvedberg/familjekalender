#!/usr/bin/env python3
"""
Familjetavlan – hämtar kalendrar (ICS) och väder och ritar dagens översikt.

Kalenderlänkarna läses från miljövariabler (GitHub Secrets), se config.json.
Resultatet sparas som out/<IMAGE_NAME>.png, plus out/index.html (tom sida).

  python3 tavla.py                 # riktig körning (kräver nätverk)
  python3 tavla.py --test          # provkörning med inbyggda exempelhändelser
"""
import argparse, json, os, re, sys, time, urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import sida

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "familjetavla/1.0"}
DAG = ["måndagen", "tisdagen", "onsdagen", "torsdagen", "fredagen", "lördagen", "söndagen"]


# ------------------------------------------------------------ klassning -----
def kind_of(title):
    t = title.lower()
    if re.search(r"(^|\s)(läslov|jullov|sportlov|påsklov|höstlov|sommarlov)|ledig|skolavslutning|julavslutning", t):
        return "lov"
    if re.search(r"prov|examen|e-check|e-koll|e-del|bedömning|seminari|redovisning|examinerande|laborationsrapport|nationell|\bnp\b", t):
        return "prov"
    if "läxa" in t:
        return "laxa"
    return "event"


def tidy(title):
    title = re.sub(r"^Reservation at ", "Bordsbokning ", title.strip())
    return re.sub(r"\s+", " ", title)


# ------------------------------------------------------------------ ICS -----
def fetch(url):
    url = re.sub(r"^webcals?://", "https://", url.strip())
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", errors="replace")


def _norm(s, e, tz):
    if isinstance(s, datetime):
        s = s.astimezone(tz) if s.tzinfo else s.replace(tzinfo=tz)
        if isinstance(e, datetime):
            e = e.astimezone(tz) if e.tzinfo else e.replace(tzinfo=tz)
        else:
            e = s
        return s, e, False
    if not e or e <= s:
        e = s + timedelta(days=1)
    return s, e, True


def parse_ics(text, frm, to, tz):
    """[(start, end, titel, heldag)] mellan frm och to (datum)."""
    try:
        import icalendar, recurring_ical_events
        cal = icalendar.Calendar.from_ical(text)
        out = []
        for ev in recurring_ical_events.of(cal).between(frm, to):
            s = ev["DTSTART"].dt
            e = ev["DTEND"].dt if ev.get("DTEND") else None
            if e is None and ev.get("DURATION"):
                e = s + ev["DURATION"].dt
            s, e, allday = _norm(s, e, tz)
            out.append((s, e, str(ev.get("SUMMARY", "")), allday))
        return out
    except ImportError:
        return _simple_ics(text, frm, to, tz)


def _dt(value, params, tz):
    if "VALUE=DATE" in params or re.fullmatch(r"\d{8}", value):
        return datetime.strptime(value[:8], "%Y%m%d").date()
    dt = datetime.strptime(value.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        return dt.replace(tzinfo=ZoneInfo("UTC")).astimezone(tz)
    m = re.search(r"TZID=([^;:]+)", params)
    try:
        z = ZoneInfo(m.group(1).strip('"')) if m else tz
    except Exception:
        z = tz
    return dt.replace(tzinfo=z).astimezone(tz)


def _simple_ics(text, frm, to, tz):
    """Reserv utan bibliotek: enstaka händelser + DAILY/WEEKLY-upprepning."""
    text = re.sub(r"\r?\n[ \t]", "", text)
    out = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        props, ex = {}, set()
        for line in block.splitlines():
            if ":" not in line:
                continue
            key, val = line.split(":", 1)
            name, _, params = key.partition(";")
            if name == "EXDATE":
                for v in val.split(","):
                    x = _dt(v, params, tz)
                    ex.add(x.date() if isinstance(x, datetime) else x)
            else:
                props.setdefault(name, (val, params))
        if "DTSTART" not in props:
            continue
        s = _dt(*props["DTSTART"], tz)
        e = _dt(*props["DTEND"], tz) if "DTEND" in props else None
        title = props.get("SUMMARY", ("", ""))[0].replace("\\,", ",").replace("\\n", " ").replace("\\;", ";")
        s, e, allday = _norm(s, e, tz)
        sd = s if allday else s.date()
        dur = e - s
        if "RRULE" not in props:
            ed = e if allday else e.date()
            if sd < to and (ed > frm or sd >= frm):
                out.append((s, e, title, allday))
            continue
        rule = dict(p.split("=", 1) for p in props["RRULE"][0].split(";") if "=" in p)
        freq, step = rule.get("FREQ"), int(rule.get("INTERVAL", 1))
        if freq not in ("DAILY", "WEEKLY"):
            continue
        until = _dt(rule["UNTIL"], "", tz) if "UNTIL" in rule else None
        until = (until.date() if isinstance(until, datetime) else until) if until else None
        count = int(rule["COUNT"]) if "COUNT" in rule else None
        byday = [["MO", "TU", "WE", "TH", "FR", "SA", "SU"].index(x[-2:]) for x in rule.get("BYDAY", "").split(",") if x]
        n, d = 0, sd
        while d < to and (until is None or d <= until):
            if freq == "DAILY":
                hit = (d - sd).days % step == 0
            else:
                wk = ((d - timedelta(d.weekday())) - (sd - timedelta(sd.weekday()))).days // 7
                hit = wk % step == 0 and d.weekday() in (byday or [sd.weekday()])
            if hit:
                n += 1
                if count and n > count:
                    break
                if d >= frm and d not in ex:
                    if allday:
                        out.append((d, d + dur, title, True))
                    else:
                        ns = datetime.combine(d, s.timetz())
                        out.append((ns, ns + dur, title, False))
            d += timedelta(days=1)
    return out


def owner(title, default, people):
    """En gemensam händelse som nämner någon vid namn hamnar hos den personen."""
    for q in people:
        if q["id"] != default["id"] and re.search(r"\b" + re.escape(q["name"]) + r"\b", title, re.I):
            return q["id"]
    return default["id"]


def load_events(cfg, frm, to, tz):
    events, missing = [], []
    for p in cfg["people"]:
        for env in p.get("calendars_env", []):
            url = os.environ.get(env, "").strip()
            if not url:
                missing.append(env)
                continue
            try:
                raw = parse_ics(fetch(url), frm, to, tz)
            except Exception as ex:
                print(f"Varning: kunde inte läsa {env}: {ex}", file=sys.stderr)
                continue
            for s, e, title, allday in raw:
                title = tidy(title)
                if any(re.search(rx, title) for rx in p.get("exclude", [])):
                    continue
                pid = owner(title, p, cfg["people"]) if p.get("assign_by_name") else p["id"]
                events.append(dict(p=pid, title=title, start=s, end=e, allday=allday, kind=kind_of(title)))
    if missing:
        print("Saknar kalenderlänk för: " + ", ".join(missing), file=sys.stderr)
    return events


# --------------------------------------------------------------- väder ------
WMO = {0: ("Klart", "sun"), 1: ("Mestadels klart", "sun"), 2: ("Halvklart", "sun_cloud"), 3: ("Mulet", "cloud"),
       45: ("Dimma", "cloud"), 48: ("Rimfrost och dimma", "cloud"),
       51: ("Lätt duggregn", "rain"), 53: ("Duggregn", "rain"), 55: ("Tätt duggregn", "rain"),
       56: ("Underkylt duggregn", "rain"), 57: ("Underkylt duggregn", "rain"),
       61: ("Lätt regn", "rain"), 63: ("Regn", "rain"), 65: ("Kraftigt regn", "rain"),
       66: ("Underkylt regn", "rain"), 67: ("Underkylt regn", "rain"),
       71: ("Lätt snöfall", "snow"), 73: ("Snöfall", "snow"), 75: ("Kraftigt snöfall", "snow"), 77: ("Kornsnö", "snow"),
       80: ("Regnskurar", "rain"), 81: ("Regnskurar", "rain"), 82: ("Kraftiga regnskurar", "rain"),
       85: ("Snöbyar", "snow"), 86: ("Kraftiga snöbyar", "snow"),
       95: ("Åska", "rain"), 96: ("Åska med hagel", "rain"), 99: ("Åska med hagel", "rain")}


def weather(cfg, today, week_start):
    w = cfg["weather"]
    url = ("https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
           "&current=temperature_2m,weather_code"
           "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"
           "&timezone=Europe%2FStockholm&forecast_days=10").format(**w)
    j = None
    for forsok in range(5):  # open-meteo svarar ibland inte direkt – försök igen
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                j = json.load(r)
            break
        except Exception as ex:
            print(f"Varning: väder, försök {forsok + 1}: {ex}", file=sys.stderr)
            time.sleep(10 * (forsok + 1))
    if j is None:
        print("Varning: inget väder", file=sys.stderr)
        return None
    dd = j["daily"]
    days = {date.fromisoformat(t): dict(hi=dd["temperature_2m_max"][i], lo=dd["temperature_2m_min"][i],
                                        p=dd["precipitation_probability_max"][i] or 0, code=dd["weather_code"][i])
            for i, t in enumerate(dd["time"])}
    cur = j.get("current", {})
    td = days.get(today)
    if not td:
        return None
    text, kind = WMO.get(cur.get("weather_code", td["code"]), ("Växlande", "cloud"))
    tkind = WMO.get(td["code"], ("", "cloud"))[1]
    word = {"snow": "snö", "rain": "regn"}.get(tkind, "nederbörd")
    D3 = ["Mån", "Tis", "Ons", "Tor", "Fre", "Lör", "Sön"]
    wk = []
    for i in (5, 6):
        x = week_start + timedelta(i)
        if x in days:
            v = days[x]
            k = WMO.get(v["code"], ("", "cloud"))[1]
            wk.append((f"{D3[i]} {x.day}", v["lo"], v["hi"], k if k in ("snow", "rain") else None, v["p"]))
    return {"place": w["place"], "kind": kind, "text": text, "now": cur.get("temperature_2m", td["hi"]),
            "high": td["hi"], "low": td["lo"], "precip": f"{td['p']} % risk för {word} idag",
            "days_label": "Helgen", "days": wk}


# ------------------------------------------------------------------ main -----
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="provkörning med exempeldata, inget nätverk")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()

    cfg = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
    tz = ZoneInfo(cfg.get("timezone", "Europe/Stockholm"))
    sida.set_people(cfg["people"])
    now = datetime.now(tz)
    today = now.date()
    ws = today - timedelta(today.weekday())
    frm, to = today - timedelta(today.weekday()), today + timedelta(35)

    # Schemalagd körning: rita bara mellan 00.00 och 02.59 svensk tid (vinter-/sommartid)
    if os.environ.get("SCHEMALAGD") == "true" and now.hour >= 3:
        print(f"Klockan är {now:%H:%M} i Sverige – hoppar över, nästa körning tar det.")
        out = os.environ.get("GITHUB_OUTPUT")
        if out:
            with open(out, "a") as f:
                f.write("hoppa=true\n")
        return

    if a.test:
        sample = open(os.path.join(HERE, "test", "exempel.ics"), encoding="utf-8").read()
        events = []
        for s, e, title, allday in _simple_ics(sample, frm, to, tz):
            events.append(dict(p="lovisa", title=tidy(title), start=s, end=e, allday=allday, kind=kind_of(title)))
        wx = {"place": "Stockholm", "kind": "sun", "text": "Klart", "now": -2, "high": -1, "low": -6,
              "precip": "10 % risk för snö idag", "days_label": "Helgen",
              "days": [("Lör 28", -5, 0, "snow", 10), ("Sön 29", 0, 3, None, 10)]}
    else:
        events = load_events(cfg, frm, to, tz)
        wx = weather(cfg, today, ws)

    dinners = {}
    mp = os.path.join(HERE, "middagar.json")
    if os.path.exists(mp):
        for k, v in json.load(open(mp, encoding="utf-8")).items():
            try:
                dinners[date.fromisoformat(k)] = v
            except ValueError:
                pass

    os.makedirs(a.out, exist_ok=True)
    name = os.environ.get("IMAGE_NAME", "tavla").strip() or "tavla"
    path = os.path.join(a.out, f"{name}.png")
    sida.render(events, wx, now, out=path, week_start=ws, dinners=dinners)
    with open(os.path.join(a.out, "index.html"), "w") as f:
        f.write("<!doctype html><title>.</title>")
    print(f"{len(events)} händelser → {path}")


if __name__ == "__main__":
    main()
