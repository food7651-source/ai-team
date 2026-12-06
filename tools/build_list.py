"""종목 목록과 가격을 모아 list.json 으로 저장한다 (GitHub Actions 에서 실행).

항목 형식: [코드, 이름, 시장, 통화, 가격, 등락률%, 자산종류]
- 국내 주식: FinanceData/marcap (KRX 일별, 전 종목)
- 국내 ETF: 네이버 금융 ETF 목록 (장중 갱신)
- 미국 주식: rreichel3/US-Stock-Symbols (시가총액 10억달러 이상)
- 미국 ETF: 주요 ETF 목록, 가격은 stooq
실패한 출처는 이전 list.json 값을 그대로 둔다.
"""
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import datetime as dt

import requests

OUT = os.path.join(os.path.dirname(__file__), "..", "list.json")
KST = dt.timezone(dt.timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (ai-team price list)"}

US_ETFS = [
    ("SPY", "SPDR S&P 500", "미국주식"), ("VOO", "Vanguard S&P 500", "미국주식"), ("IVV", "iShares Core S&P 500", "미국주식"),
    ("QQQ", "Invesco QQQ (나스닥100)", "미국주식"), ("QQQM", "Invesco NASDAQ 100", "미국주식"), ("VTI", "Vanguard Total Stock Market", "미국주식"),
    ("SCHD", "Schwab US Dividend Equity", "미국주식"), ("VYM", "Vanguard High Dividend Yield", "미국주식"), ("JEPI", "JPMorgan Equity Premium Income", "미국주식"),
    ("JEPQ", "JPMorgan Nasdaq Equity Premium Income", "미국주식"), ("SPYD", "SPDR S&P 500 High Dividend", "미국주식"), ("VIG", "Vanguard Dividend Appreciation", "미국주식"),
    ("DGRO", "iShares Core Dividend Growth", "미국주식"), ("DIA", "SPDR Dow Jones Industrial", "미국주식"), ("SOXX", "iShares Semiconductor", "미국주식"),
    ("SMH", "VanEck Semiconductor", "미국주식"), ("XLK", "Technology Select Sector SPDR", "미국주식"), ("XLV", "Health Care Select Sector SPDR", "미국주식"),
    ("XLE", "Energy Select Sector SPDR", "미국주식"), ("XLF", "Financial Select Sector SPDR", "미국주식"), ("ARKK", "ARK Innovation", "미국주식"),
    ("TQQQ", "ProShares UltraPro QQQ (3배)", "미국주식"), ("SOXL", "Direxion Semiconductor Bull 3X", "미국주식"), ("VT", "Vanguard Total World Stock", "미국주식"),
    ("VEA", "Vanguard Developed Markets", "미국주식"), ("VWO", "Vanguard Emerging Markets", "미국주식"),
    ("TLT", "iShares 20+ Year Treasury Bond", "채권"), ("IEF", "iShares 7-10 Year Treasury Bond", "채권"), ("SHY", "iShares 1-3 Year Treasury Bond", "채권"),
    ("BND", "Vanguard Total Bond Market", "채권"), ("AGG", "iShares Core US Aggregate Bond", "채권"), ("TMF", "Direxion 20+ Yr Treasury Bull 3X", "채권"),
    ("SGOV", "iShares 0-3 Month Treasury Bond", "현금"), ("BIL", "SPDR 1-3 Month T-Bill", "현금"),
    ("GLD", "SPDR Gold Shares", "금"), ("IAU", "iShares Gold Trust", "금"), ("SLV", "iShares Silver Trust", "금"),
    ("IBIT", "iShares Bitcoin Trust", "코인"), ("FBTC", "Fidelity Wise Origin Bitcoin", "코인"), ("ETHA", "iShares Ethereum Trust", "코인"),
]


def load_old():
    try:
        with open(OUT, encoding="utf-8") as f:
            d = json.load(f)
        return d
    except Exception:
        return {"items": [], "src": {}}


def kr_stocks():
    tmp = tempfile.mkdtemp()
    year = dt.datetime.now(KST).year
    subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none", "--no-checkout",
                    "https://github.com/FinanceData/marcap.git", tmp + "/m"], check=True, capture_output=True)
    path = f"data/marcap-{year}.parquet"
    subprocess.run(["git", "-C", tmp + "/m", "checkout", "HEAD", "--", path], check=True, capture_output=True)
    import pandas as pd
    d = pd.read_parquet(f"{tmp}/m/{path}")
    last = d[d["Date"] == d["Date"].max()]
    date = str(d["Date"].max())[:10]
    items = []
    for r in last.itertuples():
        if r.Market not in ("KOSPI", "KOSDAQ", "KOSDAQ GLOBAL"):
            continue
        items.append([str(r.Code), str(r.Name), "KOSPI" if r.Market == "KOSPI" else "KOSDAQ", "KRW",
                      float(r.Close), round(float(r.ChangesRatio or 0), 2), "국내주식"])
    return items, date


def etf_group(name):
    if re.search(r"채권|국채|국고|회사채|금리채|TIPS|국공채|크레딧", name):
        return "채권"
    if re.search(r"머니마켓|CD금리|KOFR|단기자금|단기통안|MMF|초단기|파킹", name):
        return "현금"
    if re.search(r"금현물|골드|금선물|^.*\s금(액티브)?$", name):
        return "금"
    if re.search(r"비트코인|이더리움|코인", name):
        return "코인"
    if re.search(r"미국|나스닥|S&P|다우|필라델피아|글로벌|선진국|빅테크|테슬라|엔비디아|애플", name):
        return "미국주식"
    return "국내주식"


def kr_etfs():
    r = requests.get("https://finance.naver.com/api/sise/etfItemList.nhn", headers=UA, timeout=30)
    r.encoding = r.apparent_encoding or "euc-kr"
    data = r.json()["result"]["etfItemList"]
    items = []
    for e in data:
        name = str(e.get("itemname", "")).strip()
        items.append([str(e["itemcode"]), name, "ETF", "KRW", float(e.get("nowVal") or 0),
                      round(float(e.get("changeRate") or 0), 2), etf_group(name)])
    return items


def clean_us_name(n):
    n = re.sub(r"\s+(Common Stock|Class [A-C] Common Stock|Ordinary Shares|American Depositary Shares.*|Common Shares.*)$", "", n)
    return n.strip()


def us_stocks():
    items = []
    for ex in ("nasdaq", "nyse", "amex"):
        url = f"https://raw.githubusercontent.com/rreichel3/US-Stock-Symbols/main/{ex}/{ex}_full_tickers.json"
        rows = requests.get(url, headers=UA, timeout=60).json()
        for x in rows:
            try:
                mc = float(x.get("marketCap") or 0)
                px = float(str(x.get("lastsale", "0")).replace("$", "").replace(",", "") or 0)
                ch = float(str(x.get("pctchange", "0")).replace("%", "") or 0)
            except ValueError:
                continue
            if mc < 1e9 or px <= 0:
                continue
            items.append([x["symbol"], clean_us_name(x.get("name", "")), ex.upper(), "USD", px, round(ch, 2), "미국주식"])
    return items


def us_etfs(old_map):
    items = []
    for sym, name, grp in US_ETFS:
        px, ch = None, 0.0
        try:
            j = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=5d&interval=1d", headers=UA, timeout=20).json()
            meta = j["chart"]["result"][0]["meta"]
            close = float(meta["regularMarketPrice"])
            prev = float(meta.get("chartPreviousClose") or meta.get("previousClose") or 0)
            if close > 0:
                items.append([sym, name, "US ETF", "USD", close, round((close / prev - 1) * 100, 2) if prev else 0.0, grp])
                continue
        except Exception:
            pass
        try:
            t = requests.get(f"https://stooq.com/q/l/?s={sym.lower()}.us&f=sd2t2ohlcvp&h&e=csv", headers=UA, timeout=20).text
            row = list(csv.DictReader(io.StringIO(t)))[0]
            close = float(row["Close"])
            prev = float(row.get("Prev") or 0) if row.get("Prev") not in (None, "", "N/D") else 0
            px = close
            ch = round((close / prev - 1) * 100, 2) if prev else 0.0
        except Exception:
            o = old_map.get(sym)
            if o:
                px, ch = o[4], o[5]
        items.append([sym, name, "US ETF", "USD", px or 0, ch, grp])
    return items


def main():
    old = load_old()
    old_map = {i[0]: i for i in old.get("items", [])}
    src = dict(old.get("src", {}))
    parts = {}
    for key, fn in (("kr", kr_stocks), ("etf", kr_etfs), ("us", us_stocks)):
        try:
            res = fn()
            if isinstance(res, tuple):
                res, date = res
                src[key] = date
            else:
                src[key] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
            if len(res) < 50:
                raise ValueError(f"{key}: too few rows ({len(res)})")
            parts[key] = res
            print(key, len(res))
        except Exception as e:  # keep previous rows for this source
            print("FAILED", key, e, file=sys.stderr)
            parts[key] = [i for i in old.get("items", []) if
                          (key == "kr" and i[2] in ("KOSPI", "KOSDAQ")) or
                          (key == "etf" and i[2] == "ETF") or
                          (key == "us" and i[2] in ("NASDAQ", "NYSE", "AMEX"))]
    parts["usetf"] = us_etfs(old_map)
    src["usetf"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    items = parts["etf"] + parts["kr"] + parts["usetf"] + parts["us"]
    out = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "src": src, "items": items}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("total", len(items))


if __name__ == "__main__":
    main()
