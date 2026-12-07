#!/usr/bin/env python3
"""Fetch end-of-day market data for Market Lab from Yahoo Finance's public chart endpoint.

Usage: python3 fetch_real.py OUT_DIR
Writes OUT_DIR/real/<id>.json (one document per symbol), OUT_DIR/realmeta/latest.json,
and OUT_DIR/writes.json (a ready-made list of ArtifactData batch writes, without if_version).
Only the chart endpoint is used (prices, 52-week range, dividends). Everything else
(volatility, drawdown, beta, correlation, dividend yield) is calculated here from those prices.
"""
import datetime as dt
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out")
UA = "Mozilla/5.0 (X11; Linux x86_64)"

# (Yahoo symbol, group, type, friendly name, one-line description)
SYMBOLS = [
    ("^GSPC", "indexes", "index", "S&P 500", "500 of the biggest US companies. The most-watched measure of 'the market'."),
    ("^IXIC", "indexes", "index", "Nasdaq Composite", "Thousands of US companies, with lots of tech."),
    ("^DJI", "indexes", "index", "Dow Jones", "30 big, famous US companies. The oldest index."),
    ("AAPL", "stocks", "stock", "Apple", "iPhone, Mac, and services like the App Store."),
    ("MSFT", "stocks", "stock", "Microsoft", "Windows, Office, Xbox and the Azure cloud."),
    ("NVDA", "stocks", "stock", "Nvidia", "Chips that power gaming PCs and AI."),
    ("ANT", "stocks", "stock", "Anthropic", "The AI company that makes Claude. New on the stock market."),
    ("AMZN", "stocks", "stock", "Amazon", "Online shopping and the AWS cloud."),
    ("GOOGL", "stocks", "stock", "Alphabet (Google)", "Google search, YouTube and Android."),
    ("META", "stocks", "stock", "Meta", "Instagram, WhatsApp and Facebook."),
    ("TSLA", "stocks", "stock", "Tesla", "Electric cars and batteries. Famous for big price swings."),
    ("NFLX", "stocks", "stock", "Netflix", "Streaming shows and movies."),
    ("DIS", "stocks", "stock", "Disney", "Movies, theme parks, Marvel, Pixar and Disney+."),
    ("NKE", "stocks", "stock", "Nike", "Sneakers and sportswear."),
    ("KO", "stocks", "stock", "Coca-Cola", "Drinks sold in almost every country. Known for steady dividends."),
    ("MCD", "stocks", "stock", "McDonald's", "Fast-food restaurants all over the world."),
    ("SONY", "stocks", "stock", "Sony", "PlayStation, music, movies and camera sensors."),
    ("NTDOY", "stocks", "stock", "Nintendo", "Switch, Mario and Pokémon (shares traded in the US)."),
    ("RBLX", "stocks", "stock", "Roblox", "The online game platform."),
    ("SPOT", "stocks", "stock", "Spotify", "Music and podcast streaming."),
    ("JPM", "stocks", "stock", "JPMorgan Chase", "The biggest bank in the US."),
    ("SPY", "funds", "etf", "S&P 500 index fund (SPY)", "One fund that owns all 500 companies in the S&P 500."),
    ("QQQ", "funds", "etf", "Nasdaq-100 fund (QQQ)", "One fund that owns 100 big Nasdaq companies, mostly tech."),
    ("VT", "funds", "etf", "Whole world fund (VT)", "Thousands of companies from all over the world in one fund."),
    ("TLT", "funds", "etf", "Long-term US bond fund (TLT)", "US government bonds that mature in 20+ years. Moves opposite to interest rates."),
    ("VNQ", "funds", "etf", "Real estate fund (VNQ)", "A fund of REITs: companies that own buildings and collect rent."),
    ("^IRX", "rates", "yield", "US 3-month interest rate", "Yearly interest on a 3-month loan to the US government."),
    ("^FVX", "rates", "yield", "US 5-year interest rate", "Yearly interest on a 5-year loan to the US government."),
    ("^TNX", "rates", "yield", "US 10-year interest rate", "The most-watched interest rate in the world."),
    ("^TYX", "rates", "yield", "US 30-year interest rate", "Yearly interest on a 30-year loan to the US government."),
    ("GC=F", "commodities", "future", "Gold", "Price of one ounce of gold, in US dollars."),
    ("CL=F", "commodities", "future", "Crude oil", "Price of one barrel of US crude oil, in US dollars."),
    ("BTC-USD", "crypto", "crypto", "Bitcoin", "The first and biggest cryptocurrency. Very volatile."),
    ("ETH-USD", "crypto", "crypto", "Ethereum", "The second-biggest cryptocurrency. Very volatile."),
    ("EURUSD=X", "fx", "fx", "Euro in US dollars", "How many US dollars one euro buys."),
    ("GBPUSD=X", "fx", "fx", "British pound in US dollars", "How many US dollars one pound buys."),
    ("USDJPY=X", "fx", "fx", "US dollar in Japanese yen", "How many yen one US dollar buys."),
    ("USDMXN=X", "fx", "fx", "US dollar in Mexican pesos", "How many pesos one US dollar buys."),
]
GROUPS = ["indexes", "stocks", "funds", "rates", "commodities", "crypto", "fx"]


def doc_id(sym):
    return sym.replace("^", "").replace("=", "-")


def fetch(sym):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym, safe="")
           + "?range=1y&interval=1d&events=div&includePrePost=false")
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(3 * (attempt + 1))
                continue
            raise
        except urllib.error.URLError:
            if attempt < 3:
                time.sleep(3 * (attempt + 1))
                continue
            raise


def ymd(d):
    return d.year * 10000 + d.month * 100 + d.day


def rnd(x):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(x, 4) if abs(x) < 50 else round(x, 2)


def stdev(xs):
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))


def parse(sym, data):
    res = data["chart"]["result"][0]
    meta = res["meta"]
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    off = meta.get("gmtoffset") or 0
    rows, opens = {}, {}
    for t, c, v, o in zip(ts, q.get("close") or [], q.get("volume") or [None] * len(ts), q.get("open") or [None] * len(ts)):
        if c is None:
            continue
        day = dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date()
        rows[day] = (c, v)
        opens[day] = o
    dates = sorted(rows)
    if not dates:
        raise ValueError("no prices")  # e.g. a new listing that hasn't traded yet: skipped, the others still update
    price = meta.get("regularMarketPrice") or rows[dates[-1]][0]
    rmt = meta.get("regularMarketTime")
    last_day = dt.datetime.fromtimestamp(rmt + off, dt.timezone.utc).date() if rmt else dates[-1]
    if last_day > dates[-1]:
        rows[last_day] = (price, None)
        dates.append(last_day)
    else:
        rows[dates[-1]] = (price, rows[dates[-1]][1])
    closes = [rows[d][0] for d in dates]
    prev = closes[-2] if len(closes) > 1 else None  # one day of prices: there is no previous close yet
    divs = (res.get("events") or {}).get("dividends") or {}
    return meta, dates, closes, prev, rows[dates[-1]][1], divs, opens.get(dates[0])


def value_on_or_before(dates, closes, target):
    for d, c in zip(reversed(dates), reversed(closes)):
        if d <= target:
            return c
    return closes[0]


def main():
    os.makedirs(os.path.join(OUT, "real"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "realmeta"), exist_ok=True)
    parsed, failed = {}, []
    for sym, group, typ, name, blurb in SYMBOLS:
        try:
            parsed[sym] = (group, typ, name, blurb) + parse(sym, fetch(sym))
        except Exception as e:  # keep going; report at the end
            failed.append({"sym": sym, "error": str(e)[:120]})
        time.sleep(0.4)

    mkt = parsed.get("^GSPC")
    mkt_map = dict(zip(mkt[5], mkt[6])) if mkt else {}
    written = []
    for sym, (group, typ, name, blurb, meta, dates, closes, prev, volume, divs, first_open) in parsed.items():
        price = closes[-1]
        last = dates[-1]
        is_yield = typ == "yield"
        # a stock that started trading within the last year (an IPO): remember the day and its very first price
        listed = None
        ftd = meta.get("firstTradeDate")
        if ftd and typ == "stock":
            listed = dt.datetime.fromtimestamp(ftd + (meta.get("gmtoffset") or 0), dt.timezone.utc).date()
            if listed <= last - dt.timedelta(days=400):
                listed = None
        if prev is None and listed and first_open:
            prev = first_open  # first day of trading: "today" is measured from the first trade
        doc = {
            "id": doc_id(sym), "sym": sym, "name": name, "longName": meta.get("longName") or meta.get("shortName") or name,
            "group": group, "type": typ, "blurb": blurb, "currency": meta.get("currency") or "",
            "exchange": meta.get("fullExchangeName") or meta.get("exchangeName") or "",
            "price": rnd(price), "prev": rnd(prev), "chg": rnd(price - prev) if prev is not None else None,
            "chgPct": rnd(price / prev - 1) if prev else None,
            "time": meta.get("regularMarketTime"), "date": ymd(last),
            "hi52": rnd(meta.get("fiftyTwoWeekHigh") or max(closes)), "lo52": rnd(meta.get("fiftyTwoWeekLow") or min(closes)),
            "volume": volume,
        }
        if listed:
            doc["listedOn"] = ymd(listed)
            doc["firstOpen"] = rnd(first_open) if first_open and abs((dates[0] - listed).days) <= 3 else None
        for key, days in (("1m", 30), ("6m", 182), ("1y", 366)):
            target = last - dt.timedelta(days=days)
            covered = (dates[0] - target).days <= 10  # only when the price history really goes back that far
            base = value_on_or_before(dates, closes, target)
            doc["ret" + key] = rnd(price / base - 1) if covered and base and not is_yield else None
            doc["pts" + key] = rnd(price - base) if covered and is_yield else None
        # risk numbers need a few weeks of prices; with less they would be noise
        if is_yield:
            diffs = [b - a for a, b in zip(closes, closes[1:])]
            doc["volDaily"] = rnd(stdev(diffs)) if len(diffs) >= 20 else None
            doc["maxDD"] = None
        else:
            rets = [b / a - 1 for a, b in zip(closes, closes[1:]) if a]
            doc["volDaily"] = rnd(stdev(rets)) if len(rets) >= 20 else None
            peak, mdd = closes[0], 0.0
            for c in closes:
                peak = max(peak, c)
                mdd = max(mdd, (peak - c) / peak)
            doc["maxDD"] = rnd(mdd) if len(closes) >= 20 else None
        doc["beta"] = doc["corr"] = None
        if mkt_map and typ in ("stock", "etf", "crypto", "future") and sym != "^GSPC":
            common = [d for d in dates if d in mkt_map]
            own = dict(zip(dates, closes))
            ra = [own[b] / own[a] - 1 for a, b in zip(common, common[1:])]
            rm = [mkt_map[b] / mkt_map[a] - 1 for a, b in zip(common, common[1:])]
            if len(ra) > 30:
                ma, mm = sum(ra) / len(ra), sum(rm) / len(rm)
                cov = sum((x - ma) * (y - mm) for x, y in zip(ra, rm)) / len(ra)
                var_m = sum((y - mm) ** 2 for y in rm) / len(rm)
                sa, sm = stdev(ra), stdev(rm)
                doc["beta"] = rnd(cov / var_m) if var_m else None
                doc["corr"] = rnd(cov / (sa * sm)) if sa and sm else None
        div_ttm = 0.0
        div_n = 0
        for d in divs.values():
            when = dt.datetime.fromtimestamp(d["date"], dt.timezone.utc).date()
            if when > last - dt.timedelta(days=365):
                div_ttm += d.get("amount") or 0
                div_n += 1
        doc["divTTM"] = rnd(div_ttm) if typ in ("stock", "etf") else None
        doc["divCount"] = div_n if typ in ("stock", "etf") else None
        doc["divYield"] = rnd(div_ttm / price) if typ in ("stock", "etf") and price else None
        doc["closes"] = [rnd(c) for c in closes]
        doc["dates"] = [ymd(d) for d in dates]
        path = os.path.join(OUT, "real", doc["id"] + ".json")
        with open(path, "w") as f:
            json.dump(doc, f, separators=(",", ":"))
        written.append({"op": "set", "collection": "real", "doc_id": doc["id"], "file_path": path})

    now = dt.datetime.now(dt.timezone.utc)
    meta_doc = {
        "asOf": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "marketDate": ymd(mkt[5][-1]) if mkt else None,
        "marketTime": mkt[4].get("regularMarketTime") if mkt else None,
        "source": "Yahoo Finance", "count": len(parsed), "failed": failed, "groups": GROUPS,
        # every symbol stays listed: if one fails today, the app keeps showing its last saved prices
        "order": [doc_id(s[0]) for s in SYMBOLS],
    }
    meta_path = os.path.join(OUT, "realmeta", "latest.json")
    with open(meta_path, "w") as f:
        json.dump(meta_doc, f, separators=(",", ":"))
    written.append({"op": "set", "collection": "realmeta", "doc_id": "latest", "file_path": meta_path})
    with open(os.path.join(OUT, "writes.json"), "w") as f:
        json.dump(written, f, indent=1)
    print(json.dumps({"ok": len(parsed), "failed": failed, "marketDate": meta_doc["marketDate"], "asOf": meta_doc["asOf"]}))


if __name__ == "__main__":
    main()
