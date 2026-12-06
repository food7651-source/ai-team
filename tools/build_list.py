"""종목 목록과 가격을 모아 list.json 으로 저장한다 (GitHub Actions 에서 실행).

항목 형식: [코드, 이름, 시장, 통화, 가격, 등락률%, 자산종류, 다른 이름(선택)]
- 국내 주식: FinanceData/marcap (KRX 일별, 전 종목)
- 국내 ETF: 네이버 금융 ETF 목록 (장중 갱신)
- 미국 주식: rreichel3/US-Stock-Symbols (전 종목) + 한글 이름(네이버 해외주식, 주요 종목 사전)
- 코인: 업비트 원화 시세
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


US_KO = {"AAPL":"애플","MSFT":"마이크로소프트","NVDA":"엔비디아","AMZN":"아마존","GOOGL":"알파벳 A","GOOG":"알파벳 C","META":"메타","TSLA":"테슬라","AVGO":"브로드컴","BRK.B":"버크셔 해서웨이 B","BRK/B":"버크셔 해서웨이 B",
"LLY":"일라이릴리","JPM":"JP모건","V":"비자","MA":"마스터카드","UNH":"유나이티드헬스","XOM":"엑슨모빌","JNJ":"존슨앤드존슨","WMT":"월마트","PG":"프록터앤드갬블","HD":"홈디포","COST":"코스트코","ORCL":"오라클","NFLX":"넷플릭스",
"AMD":"AMD","INTC":"인텔","QCOM":"퀄컴","TXN":"텍사스인스트루먼트","MU":"마이크론","AMAT":"어플라이드머티리얼즈","KLAC":"KLA","LRCX":"램리서치","ASML":"ASML","TSM":"TSMC","ARM":"ARM 홀딩스","SMCI":"슈퍼마이크로컴퓨터",
"CRM":"세일즈포스","ADBE":"어도비","NOW":"서비스나우","PLTR":"팔란티어","SNOW":"스노우플레이크","CRWD":"크라우드스트라이크","PANW":"팔로알토네트웍스","FTNT":"포티넷","NET":"클라우드플레어","DDOG":"데이터독","SHOP":"쇼피파이","UBER":"우버",
"ABNB":"에어비앤비","PYPL":"페이팔","SQ":"블록","XYZ":"블록","COIN":"코인베이스","MSTR":"스트래티지","HOOD":"로빈후드","SOFI":"소파이","RIVN":"리비안","LCID":"루시드","NIO":"니오","BABA":"알리바바","PDD":"PDD 홀딩스","JD":"징둥닷컴",
"KO":"코카콜라","PEP":"펩시코","MCD":"맥도날드","SBUX":"스타벅스","NKE":"나이키","DIS":"디즈니","CMCSA":"컴캐스트","T":"AT&T","VZ":"버라이즌","TMUS":"T모바일","BA":"보잉","CAT":"캐터필러","DE":"디어","GE":"GE 에어로스페이스","HON":"하니웰",
"LMT":"록히드마틴","RTX":"RTX","NOC":"노스럽그러먼","UNP":"유니온퍼시픽","UPS":"UPS","FDX":"페덱스","ADP":"ADP","IBM":"IBM","CSCO":"시스코","ACN":"액센츄어","INTU":"인튜이트","AMGN":"암젠","ABBV":"애브비","MRK":"머크","PFE":"화이자",
"ABT":"애보트","TMO":"써모피셔","ISRG":"인튜이티브서지컬","GILD":"길리어드","BMY":"브리스톨마이어스","CVS":"CVS헬스","MRNA":"모더나","NVO":"노보노디스크","BAC":"뱅크오브아메리카","WFC":"웰스파고","C":"씨티그룹","GS":"골드만삭스","MS":"모건스탠리",
"BLK":"블랙록","SCHW":"찰스슈왑","AXP":"아메리칸익스프레스","O":"리얼티인컴","CVX":"셰브론","COP":"코노코필립스","NEE":"넥스트에라에너지","DUK":"듀크에너지","SO":"서던컴퍼니","LIN":"린데","SPGI":"S&P글로벌","MCO":"무디스","BKNG":"부킹홀딩스",
"LOW":"로우스","TGT":"타겟","CMG":"치폴레","LULU":"룰루레몬","ROKU":"로쿠","SPOT":"스포티파이","RBLX":"로블록스","U":"유니티","EA":"일렉트로닉아츠","TTWO":"테이크투","IONQ":"아이온큐","QBTS":"디웨이브","RGTI":"리게티","SOUN":"사운드하운드",
"APLD":"어플라이드디지털","IREN":"아이렌","RKLB":"로켓랩","ASTS":"AST 스페이스모바일","SPCX":"스페이스X","OKLO":"오클로","SMR":"뉴스케일파워","VST":"비스트라","CEG":"컨스텔레이션에너지","GEV":"GE 버노바","ANET":"아리스타네트웍스","DELL":"델",
"HPE":"HPE","MRVL":"마벨","ON":"온세미","ADI":"아날로그디바이스","NXPI":"NXP","CDNS":"케이던스","SNPS":"시놉시스","WDAY":"워크데이","TEAM":"아틀라시안","ZS":"지스케일러","OKTA":"옥타","MDB":"몽고DB","APP":"앱러빈","TTD":"트레이드데스크",
"DASH":"도어대시","CPNG":"쿠팡","SE":"씨","MELI":"메르카도리브레","GME":"게임스탑","AMC":"AMC","F":"포드","GM":"GM","TM":"도요타","SONY":"소니","WBD":"워너브라더스디스커버리","PARA":"파라마운트","ET":"에너지트랜스퍼","EPD":"엔터프라이즈프로덕츠",
"SCHD":"슈왑 미국 배당","SPY":"S&P500 SPDR","VOO":"뱅가드 S&P500","QQQ":"나스닥100 인베스코","JEPI":"JP모건 커버드콜","JEPQ":"JP모건 나스닥 커버드콜","TQQQ":"나스닥100 3배","SOXL":"반도체 3배","TLT":"미국 장기국채","GLD":"금 SPDR","IBIT":"아이셰어즈 비트코인"}


def fnum(v):
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except (TypeError, ValueError):
        return None


US_LIVE = {}
EXT = {}


def over(r, code, reg):
    """프리장·애프터장·NXT 시간외 가격 (정규장 종가 대비 등락)"""
    if str(r.get("marketStatus") or "").upper() == "OPEN":
        return  # 정규장 중에는 정규장 가격만
    o = r.get("overMarketPriceInfo") or {}
    px = fnum(o.get("overPrice"))
    if not px or not reg:
        return
    ty, st = str(o.get("tradingSessionType") or "").upper(), str(o.get("overMarketStatus") or "").upper()
    if "PRE" in ty:
        lab = "프리장"
    elif "AFTER" in ty:
        lab = "애프터장"
    elif st == "OPEN":
        lab = "시간외"
    elif abs(px / reg - 1) > 1e-6:
        lab = "시간외 마감"
    else:
        return
    if st and st != "OPEN" and lab in ("프리장", "애프터장"):
        lab += " 마감"
    t = str(o.get("localTradedAt") or "")[11:16] if st == "OPEN" else ""
    if code.isdigit():
        lab = "NXT " + lab
    EXT[code] = [lab, px, round((px / reg - 1) * 100, 2), t]


def naver_us_names():
    names = {}
    for ex in ("NASDAQ", "NYSE", "AMEX"):
        for page in range(1, 41):
            try:
                j = requests.get(f"https://api.stock.naver.com/stock/exchange/{ex}/marketValue?page={page}&pageSize=100", headers=UA, timeout=20).json()
            except Exception:
                break
            rows = j.get("stocks") if isinstance(j, dict) else j
            if not rows:
                break
            for r in rows:
                sym = r.get("symbolCode") or (r.get("reutersCode") or "").split(".")[0]
                nm = r.get("stockName") or r.get("stockNameKor")
                if sym and nm and re.search(r"[가-힣]", nm):
                    names[sym.upper()] = nm.strip()
                px, ch = fnum(r.get("closePrice")), fnum(r.get("fluctuationsRatio"))
                if sym and px and px > 0:
                    US_LIVE[sym.upper()] = (px, ch or 0.0)
                    over(r, sym.upper(), px)
    return names


def kr_live():
    """네이버 시가총액 목록으로 국내 주식 장중 가격 (marcap 종가 위에 덮어쓰기)"""
    live = {}
    for mk in ("KOSPI", "KOSDAQ"):
        for page in range(1, 30):
            try:
                j = requests.get(f"https://m.stock.naver.com/api/stocks/marketValue/{mk}?page={page}&pageSize=100", headers=UA, timeout=20).json()
            except Exception:
                break
            rows = j.get("stocks") if isinstance(j, dict) else j
            if not rows:
                break
            for r in rows:
                code = str(r.get("itemCode") or r.get("reutersCode") or "")
                px, ch = fnum(r.get("closePrice")), fnum(r.get("fluctuationsRatio"))
                if code and px and px > 0:
                    live[code] = (px, ch or 0.0)
                    over(r, code, px)
    return live


IDX = [("^KS11", "코스피"), ("^KQ11", "코스닥"), ("^IXIC", "나스닥"), ("^GSPC", "S&P500"), ("NQ=F", "나스닥 선물"), ("KRW=X", "원/달러"), ("GC=F", "금 (온스)")]


def indices():
    out = []
    for sym, name in IDX:
        try:
            j = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=5m&includePrePost=true", headers=UA, timeout=20).json()
            res = j["chart"]["result"][0]
            meta = res["meta"]
            px = float(meta["regularMarketPrice"])
            prev = float(meta.get("chartPreviousClose") or meta.get("previousClose") or 0)
            closes = [round(c, 2) for c in (res.get("indicators", {}).get("quote", [{}])[0].get("close") or []) if c]
            out.append([sym, name, round(px, 2), round((px / prev - 1) * 100, 2) if prev else 0.0, closes[-80:]])
        except Exception as e:
            print("FAILED idx", sym, e, file=sys.stderr)
    return out


def coins():
    mk = requests.get("https://api.upbit.com/v1/market/all?isDetails=false", headers=UA, timeout=20).json()
    krw = [m for m in mk if m["market"].startswith("KRW-")]
    items = []
    for i in range(0, len(krw), 100):
        part = krw[i:i + 100]
        tk = requests.get("https://api.upbit.com/v1/ticker?markets=" + ",".join(m["market"] for m in part), headers=UA, timeout=20).json()
        info = {m["market"]: m for m in part}
        for t in tk:
            m = info.get(t["market"], {})
            sym = t["market"].split("-", 1)[1]
            items.append([sym, m.get("korean_name", sym), "업비트", "KRW", float(t["trade_price"]),
                          round(float(t.get("signed_change_rate") or 0) * 100, 2), "코인", m.get("english_name", "")])
    return items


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
            if px <= 0:
                continue
            items.append([x["symbol"], clean_us_name(x.get("name", "")), ex.upper(), "USD", px, round(ch, 2), "미국주식", mc])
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
    for key, fn in (("kr", kr_stocks), ("etf", kr_etfs), ("us", us_stocks), ("coin", coins)):
        try:
            res = fn()
            if isinstance(res, tuple):
                res, date = res
                src[key] = date
            else:
                src[key] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
            if len(res) < (20 if key == "coin" else 50):
                raise ValueError(f"{key}: too few rows ({len(res)})")
            parts[key] = res
            print(key, len(res))
        except Exception as e:  # keep previous rows for this source
            print("FAILED", key, e, file=sys.stderr)
            parts[key] = [i for i in old.get("items", []) if
                          (key == "kr" and i[2] in ("KOSPI", "KOSDAQ")) or
                          (key == "etf" and i[2] == "ETF") or
                          (key == "us" and i[2] in ("NASDAQ", "NYSE", "AMEX")) or
                          (key == "coin" and i[2] == "업비트")]
    # 미국 종목 한글 이름 붙이기 (네이버 + 사전), 시가총액 순 정렬
    ko = dict(US_KO)
    try:
        nv = naver_us_names()
        print("naver names", len(nv))
        for k, v in nv.items():
            ko.setdefault(k, v)
    except Exception as e:
        print("FAILED naver names", e, file=sys.stderr)
    us = parts["us"]
    if us and len(us[0]) >= 8 and not isinstance(us[0][7], str):
        us.sort(key=lambda r: -float(r[7] or 0))
    for r in us:
        r[:] = r[:7]
        k = ko.get(r[0].upper())
        if k and k != r[1]:
            r.append(r[1])
            r[1] = k
    parts["us"] = us
    # 장중 가격 덮어쓰기 (국내: 네이버 시총 목록, 미국: 네이버 해외 시총 목록)
    now = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    try:
        kl = kr_live()
        n = 0
        for r in parts["kr"]:
            v = kl.get(r[0])
            if v:
                r[4], r[5] = v[0], round(v[1], 2); n += 1
        print("kr live", n)
        if n > 500:
            src["kr"] = now
    except Exception as e:
        print("FAILED kr live", e, file=sys.stderr)
    n = 0
    for r in parts["us"]:
        v = US_LIVE.get(r[0].upper())
        if v:
            r[4], r[5] = v[0], round(v[1], 2); n += 1
    print("us live", n)
    if n > 1000:
        src["us"] = now
    parts["usetf"] = us_etfs(old_map)
    for r in parts["usetf"]:
        k = ko.get(r[0])
        if k:
            r.append(r[1]); r[1] = k
    src["usetf"] = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    items = parts["etf"] + parts["kr"] + parts["coin"] + parts["usetf"] + parts["us"]
    out = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "src": src, "items": items}
    idx = indices()
    out["idx"] = idx if len(idx) >= 3 else old.get("idx", idx)
    out["ext"] = EXT
    print("ext", len(EXT))
    print("idx", len(idx))
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("total", len(items))


if __name__ == "__main__":
    main()
