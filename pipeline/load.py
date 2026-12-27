"""Parse Cricsheet JSON into one flat row per delivery plus one record per match."""
import json, os, zipfile
from collections import defaultdict
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE = os.path.join(ROOT, "data", "ipl_json.zip")

# Same franchise, new name. Deccan Chargers and Sunrisers are different franchises.
FRANCHISE = {
    "Mumbai Indians": "MI", "Kolkata Knight Riders": "KKR", "Chennai Super Kings": "CSK",
    "Rajasthan Royals": "RR", "Royal Challengers Bangalore": "RCB", "Royal Challengers Bengaluru": "RCB",
    "Sunrisers Hyderabad": "SRH", "Kings XI Punjab": "PBKS", "Punjab Kings": "PBKS",
    "Delhi Daredevils": "DC", "Delhi Capitals": "DC", "Gujarat Titans": "GT", "Deccan Chargers": "DCH",
    "Lucknow Super Giants": "LSG", "Pune Warriors": "PWI", "Gujarat Lions": "GL",
    "Rising Pune Supergiant": "RPS", "Rising Pune Supergiants": "RPS", "Kochi Tuskers Kerala": "KTK",
}
VENUE_ALIAS = {
    "Sardar Patel Stadium, Motera": "Narendra Modi Stadium",
    "Feroz Shah Kotla": "Arun Jaitley Stadium",
    "Punjab Cricket Association IS Bindra Stadium": "PCA Stadium, Mohali",
    "Punjab Cricket Association Stadium": "PCA Stadium, Mohali",
    "Dr DY Patil Sports Academy": "DY Patil Stadium",
    "Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium": "Ekana Stadium",
    "Andhra Cricket Association-Visakhapatnam District Cricket Association Stadium": "ACA-VDCA Stadium",
    "Maharaja Yadavindra Singh International Cricket Stadium": "Mullanpur Stadium",
}
CURRENT = {"RCB": "Royal Challengers Bengaluru", "PBKS": "Punjab Kings", "DC": "Delhi Capitals", "RPS": "Rising Pune Supergiant"}
NAMES = {code: CURRENT.get(code, name) for name, code in FRANCHISE.items()}
NEW = []
NOT_A_DISMISSAL = {"retired hurt"}
NOT_BOWLERS = {"run out", "retired hurt", "retired out", "obstructing the field"}


def venue_name(v):
    for k, new in VENUE_ALIAS.items():
        if v.startswith(k):
            return new
    return v.split(",")[0]


def register(team):
    """A name not seen before becomes a new franchise, so a new team never stops an update.

    A renamed team would look new too, so train.py prints a warning: add the new name to FRANCHISE."""
    if team in FRANCHISE: return
    words = [w for w in team.split() if w[0].isalnum()]
    base = "".join(w[0] for w in words).upper() if len(words) > 1 else team[:3].upper()
    base = "".join(c for c in base if c.isascii() and c.isalnum()) or "NEW"
    code, k = base, 2
    while code in NAMES: code, k = f"{base}{k}", k + 1
    FRANCHISE[team] = code; NAMES[code] = team; NEW.append(team)


def load():
    raw = []
    with zipfile.ZipFile(ARCHIVE) as z:          # read in place; nothing is unpacked to disk
        for n in z.namelist():
            if n.endswith(".json"):
                m = json.loads(z.read(n))
                if any(o["deliveries"] for x in m.get("innings", []) for o in x.get("overs", [])): raw.append((n[:-5], m))
    raw.sort(key=lambda t: (t[1]["info"]["dates"][0], t[1]["info"].get("event", {}).get("match_number", 999), int(t[0])))

    matches, rows, names = [], [], {}
    for mi, (mid, m) in enumerate(raw):
        i, out = m["info"], m["info"]["outcome"]
        reg = i["registry"]["people"]
        teams = i["teams"]
        for t in teams: register(t)
        inns = [x for x in m["innings"] if not x.get("super_over")]
        first = inns[0]["team"]
        second = [t for t in teams if t != first][0]
        target = inns[1].get("target", {}) if len(inns) > 1 else {}
        overs = target.get("overs", 20)
        max_balls = int(overs) * 6 + round((overs % 1) * 10)
        rec = dict(
            id=mid, date=i["dates"][0], season=int(i["dates"][0][:4]), t1=first, t2=second,
            venue=venue_name(i["venue"]), ground=i["venue"].split(",")[0].replace(".", ""), city=i.get("city") or venue_name(i["venue"]).split()[0],
            stage=i.get("event", {}).get("stage"), no=i.get("event", {}).get("match_number"),
            toss=i["toss"]["winner"], toss_dec=i["toss"]["decision"],
            winner=out.get("winner"), eliminator=out.get("eliminator"),
            result=out.get("result"), by=out.get("by", {}), dls="method" in out,
            pom=(i.get("player_of_match") or [None])[0],
            max_balls=max_balls, target=target.get("runs"), scores=[],
            players={t: [reg[p] for p in i["players"][t]] for t in teams},
        )
        for inn_no, inn in enumerate(inns[:2]):
            if not inn.get("overs"): continue
            score = wk = legal = 0
            for o in inn["overs"]:
                for b in o["deliveries"]:
                    ex = b.get("extras", {})
                    wide, nb = "wides" in ex, "noballs" in ex
                    kinds = [w for w in b.get("wickets", []) if w["kind"] not in NOT_A_DISMISSAL]
                    for n in (b["batter"], b["bowler"], b["non_striker"]):
                        names[reg[n]] = n
                    before = (score, wk, legal)
                    score += b["runs"]["total"]; wk += len(kinds); legal += not (wide or nb)
                    w = kinds[0] if kinds else None
                    if w: names[reg[w["player_out"]]] = w["player_out"]
                    rows.append(dict(
                        m=mi, inn=inn_no, over=o["over"], bat=reg[b["batter"]], bowl=reg[b["bowler"]], non=reg[b["non_striker"]],
                        r=b["runs"]["batter"], tot=b["runs"]["total"], wide=wide, nb=nb,
                        byes=ex.get("byes", 0) + ex.get("legbyes", 0) + ex.get("penalty", 0),
                        boundary=not b["runs"].get("non_boundary", False),
                        wk=len(kinds), kind=w["kind"] if w else None, out=reg[w["player_out"]] if w else None,
                        bw=bool(w) and w["kind"] not in NOT_BOWLERS,
                        s0=before[0], w0=before[1], b0=before[2], s1=score, w1=wk, b1=legal))
            rec["scores"].append([score, wk, legal])
        matches.append(rec)
    D = {k: np.array([r[k] for r in rows]) for k in rows[0] if k not in ("kind", "out")}
    D["kind"] = np.array([r["kind"] or "" for r in rows]); D["out"] = np.array([r["out"] or "" for r in rows])
    D["season"] = np.array([m["season"] for m in matches])[D["m"]]
    return matches, D, names
