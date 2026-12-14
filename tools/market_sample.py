"""Read-only smoke test. Only aggregate checks are printed; no output files."""
import hashlib
import json
# Independent closed limit-up code-set checksums from kanpanba.com/limit/YYYY-MM-DD
EXPECTED = {
    "20261208": "fb2b0245a07bc030f1bb1bf46bd1444ed828a7de1330462d86c81d84e7dfe29e",
    "20261209": "0201850df44b709aac57adc2a7c896ce6bb775a17596ecabe4d3dc72f30cd1cf",
    "20261210": "8b5b2a2db0fcdaa5fb04a59b40f3c7541125fce14ecb3a1d725bc7d6078cd92a",
    "20261211": "bd48e27ff8914eaa53547efadea7fee478a25ab185660a2be2ae758e1ccf99b8",
    "20261214": "3b25843476f8ab46ae6b005628f5be4b75409143aed857fe97b3c29aa93cc47c"
}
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

def pool(day, route, sort, page_size=10000, reference_day=None):
    # Public Eastmoney quote pool parameters as used by AKShare stock_ztb_em.
    def page(index):
        return get("https://push2ex.eastmoney.com/" + route, dict(
            ut="7eea3edcaed734bea9cbfc24409ed989", dpt="wz.ztzt", Pageindex=index,
            pagesize=page_size, sort=sort, date=day))["data"]
    data = page(0)
    rows = list(data["pool"])
    n = int(data["tc"])
    if n > 6000:
        raise ValueError("unexpected total")
    for i in range(1,math.ceil(n/page_size)):
        time.sleep(1)
        part = page(i)
        if part["qdate"] != data["qdate"] or int(part["tc"]) != n:
            raise ValueError("snapshot changed")
        rows.extend(part["pool"])
    same = str(data.get("qdate", "")).replace("-", "") == day
    count = len(rows)
    codes = {r["c"] for r in rows if re.fullmatch(r"\d{6}", str(r["c"]))}
    print("CHECK", day, route, "n", count, "unique", len(codes), "date_ok", same,
          "total_ok", str(data.get("tc")) == str(count))
    if route == "getTopicZTPool":
        ref = hashlib.sha256(",".join(sorted(codes)).encode()).hexdigest() == EXPECTED.get(day)
        qdate = str(data.get("qdate",""))
        print("CHECK", day, "source_qdate", qdate if qdate.isdigit() else "unknown",
              "exact_external_match",ref, "turnover_present",sum(isinstance(r.get("hs"),(float,int)) for r in rows))
        if day in EXPECTED and not ref:
            raise ValueError("cross-source conflict")
        # The historical endpoint can report the latest quote date for older requests.
        same = same or (ref and day < "20261214")
    if reference_day is not None:
        same = same or str(data.get("qdate")) == reference_day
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
    daily = feeds[:2]
    for d in ("20261210","20261209","20261208"):
        daily.append(attempt(d,lambda: pool(d,"getTopicZTPool","fbt:asc")))
        time.sleep(1)
    for i, d in enumerate(("20261214","20261211","20261210","20261209","20261208")):
        if daily[i] is None:
            daily[i] = attempt("repaginate_"+d,lambda:pool(d,"getTopicZTPool","amount:desc",50))
    if all(daily[:4]):
        print("CHECK four_day_unique",len(set().union(*daily[:4])))
    if feeds[2]:
        print("CHECK disputed_close_in_broken","603119" in feeds[2])
    ready = ready and all(daily)
    yest = attempt("yesterday",lambda:pool(day,"getYesterdayZTPool","zs:desc"))
    if yest and feeds[1]:
        print("CHECK previous_matches_yesterday",set(yest)==set(feeds[1]))
    print("CHECK sample_ready",bool(ready and concept))
    sys.exit(0 if ready and concept else 1)
