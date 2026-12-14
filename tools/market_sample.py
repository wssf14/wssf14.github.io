"""Read-only smoke test. Only aggregate checks are printed; no output files."""
import json
import math
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

def get(url, params=None):
    if params:
        url += "?" + urlencode(params)
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "MarketDataCheck/1.0"})
    with urlopen(req, timeout=10) as r:
        return json.loads(r.read(4_000_000))

def attempt(key, fn):
    try:
        result = fn()
        if result is False:
            raise ValueError("checks failed")
        print("CHECK", key, "OK", flush=True)
        return result
    except Exception as ex:
        print("CHECK", key, "FAILED", type(ex).__name__, getattr(ex, "code", ""), flush=True)
        return None

def pool(day, route, sort):
    # Public Eastmoney quote pool parameters as used by AKShare stock_ztb_em.
    data = get("https://push2ex.eastmoney.com/" + route, dict(
        ut="7eea3edcaed734bea9cbfc24409ed989", dpt="wz.ztzt", Pageindex=0,
        pagesize=10000, sort=sort, date=day))["data"]
    rows = data["pool"]
    same = str(data.get("qdate", "")).replace("-", "") == day
    count = len(rows)
    codes = {r["c"] for r in rows if re.fullmatch(r"\d{6}", str(r["c"]))}
    print("CHECK", day, route, "n", count, "unique", len(codes), "date_ok", same,
          "total_ok", str(data.get("tc")) == str(count))
    if not same or len(codes) != count or str(data.get("tc")) != str(count):
        raise ValueError("unverified snapshot")
    return {r["c"]: r for r in rows}

def sector(fs):
    data = get("https://push2.eastmoney.com/api/qt/clist/get", dict(
        pn=1, pz=100, po=1, np=1, fltt=2, invt=2, fid="f3", fs=fs, fields="f12,f14"))["data"]
    if not data["diff"]:
        raise ValueError("empty")
    return data["diff"]

def concepts(up):
    themes = sector("m:90 t:3 f:!50")
    ids = [r["f12"] for r in themes if re.fullmatch("BK[0-9]+", str(r["f12"]))]
    if not ids:
        raise ValueError("missing concept ID")
    sample = set()
    for bid in ids[:3]:
        time.sleep(1)
        members = sector("b:" + bid + " f:!50")
        sample.update(r["f12"] for r in members if re.fullmatch(r"\d{6}", str(r["f12"])))
    print("CHECK concept_sample", min(len(ids),3), "members", len(sample),
          "up_overlap", len(sample.intersection(up)) if up else "NA")
    if not sample:
        raise ValueError("no stocks")
    return True

def agu(day):
    iso = datetime.strptime(day, "%Y%m%d").date().isoformat()
    obj = get("https://agu-app.com/daily/" + iso + ".json")
    date_match = iso in json.dumps(obj)
    print("CHECK agu_json date_found", date_match)
    return date_match

def metrics(up, prev, broken, down):
    if not up or not prev or broken is None or down is None:
        return False
    ok = all(not (set(up) & set(d)) for d in [broken, down])
    valid = sum(isinstance(x.get("hs"),(int,float)) and math.isfinite(x["hs"])
                and x["hs"] >= 0 for x in up.values())
    levels = {k: int(v["lbc"]) for k,v in up.items()}
    streak = {k:int(v["lbc"]) for k,v in prev.items() if int(v["lbc"]) >= 2}
    passed = sum(levels.get(k) == h+1 for k,h in streak.items())
    print("CHECK turnover", valid, "/", len(up), "no_conflicts", ok,
          "seal_pct", round(100*len(up)/(len(up)+len(broken)),2),
          "highest", max(levels.values()), "streak", sum(h>1 for h in levels.values()),
          "advanced", passed, "/", len(streak))
    return ok and valid == len(up)

if __name__ == "__main__":
    day, prior = sys.argv[1:]
    print("CHECK start", datetime.now(timezone(timedelta(hours=8))).isoformat(), day, prior, flush=True)
    feeds = []
    for key,d,route,sort in [("up",day,"getTopicZTPool","fbt:asc"),
                             ("prev",prior,"getTopicZTPool","fbt:asc"),
                             ("broken",day,"getTopicZBPool","fbt:asc"),
                             ("down",day,"getTopicDTPool","fund:asc")]:
        feeds.append(attempt(key, lambda: pool(d,route,sort)))
        time.sleep(1)
    ready = attempt("metrics",lambda: metrics(*feeds))
    concept = attempt("concept",lambda: concepts(feeds[0]))
    attempt("secondary",lambda: agu(day))
    print("CHECK sample_ready",bool(ready and concept))
    sys.exit(0 if ready and concept else 1)
