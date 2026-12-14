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
        same = same or (ref and reference_day is not None)
    # Historical qdate can refer to the latest session. Check membership
    # with the following session's previous-day pool before using these rows.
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

TRIAL = ["20261215", "20261216", "20261217", "20261218", "20261221"]
HISTORY = ["20261209", "20261210", "20261211", "20261214"]
CST = timezone(timedelta(hours=8))

def checked(day, route, sort, latest):
    ref = None if day == latest else latest
    rows = attempt(route + day, lambda: pool(day, route, sort, reference_day=ref))
    if rows is None:
        time.sleep(2)
        order = "amount:desc" if route == "getTopicZTPool" else sort
        rows = attempt("retry_" + day, lambda: pool(day, route, order, 50, ref))
    time.sleep(1)
    return rows

def run(day):
    dates = HISTORY + TRIAL
    end = dates.index(day) + 1
    window = dates[end-4:end][::-1]
    daily = [checked(d, "getTopicZTPool", "fbt:asc", day) for d in window]
    broken = checked(day, "getTopicZBPool", "fbt:asc", day)
    down = checked(day, "getTopicDTPool", "fund:asc", day)
    concept = attempt("concept", lambda: concepts(daily[0]))
    verified = all(daily)
    for i in range(3):
        previous = checked(window[i], "getYesterdayZTPool", "zs:desc", day)
        match = bool(previous and daily[i+1] and set(previous) == set(daily[i+1]))
        print("CHECK", window[i+1], "previous_membership_match", match)
        verified = verified and match
    if not verified:
        print("CHECK incomplete four-session window; metrics withheld")
        return False
    print("CHECK four_day_unique",len(set().union(*daily)))
    ok = attempt("metrics",lambda: metrics(daily[0],daily[1],broken,down))
    return bool(ok and concept)

def target(now, replay):
    if replay:
        return "20261214"
    day = now.strftime("%Y%m%d")
    if day in TRIAL and now.hour >= 20:
        return day
    return None

if __name__ == "__main__":
    now = datetime.now(CST)
    day = target(now, sys.argv[1:] == ["--replay"])
    if day is None:
        print("Outside the five-date trial. No market requests.")
        sys.exit(0)
    print("CHECK start",now.isoformat(),"target",day,flush=True)
    ready = run(day)
    print("CHECK sample_ready",ready, "finished",datetime.now(CST).isoformat())
    sys.exit(0 if ready else 1)
