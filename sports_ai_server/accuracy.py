"""Accuracy reporting for pre-event audited paper picks.

Unverified historical records are reported separately, never silently counted as tested.
"""
from collections import defaultdict
from datetime import datetime, timezone

def timestamp(v):
    try:
        return datetime.fromisoformat(str(v).replace("Z","+00:00")).astimezone(timezone.utc)
    except (ValueError, TypeError, AttributeError):
        return None

def metrics(picks, audits):
    verified=[]
    legacy=[]
    pending=0
    void=0
    for p in picks:
        status=p["status"]
        a=audits.get(p["id"])
        eligible=bool(a and a["version"]=="v2" and a["data_valid"]==1
                      and timestamp(p["created"]) and timestamp(a["start"])
                      and timestamp(p["created"]) < timestamp(a["start"])
                      and a["selection"]==p["selection"]
                      and abs(a["decimal"]-p["decimal"])<0.000001)
        if status=="void":
            void+=1
        elif status=="pending":
            pending+=1
        elif status in ("won","lost"):
            if eligible: verified.append(p)
            else: legacy.append(p)
    wins=sum(p["status"]=="won" for p in verified)
    count=len(verified)
    stakes=sum(p["stake"] for p in verified)
    profit=sum(p["payout"]-p["stake"] for p in verified)
    def rate(n,d):
        return round(n*100/d,2) if d else None
    groups=defaultdict(list)
    for p in verified:
        groups[p["sport"]].append(p)
    per_sport=[]
    for sport,rows in sorted(groups.items()):
        w=sum(x["status"]=="won" for x in rows)
        s=sum(x["stake"] for x in rows)
        pnl=sum(x["payout"]-x["stake"] for x in rows)
        per_sport.append({"sport":sport,"settled":len(rows),"won":w,
            "lost":len(rows)-w,"hit_rate":rate(w,len(rows)),
            "profit":round(pnl,2),"roi":rate(pnl,s)})
    return {"settled":count,"won":wins,"lost":count-wins,
        "hit_rate":rate(wins,count),"roi":rate(profit,stakes),
        "profit":round(profit,2),"staked":round(stakes,2),
        "pending":pending,"void":void,"excluded_legacy":len(legacy),
        "per_sport":per_sport,
        "method":"Only v2 audited pre-event, settled, valid-data picks. Void, pending and old unaudited records excluded."}
