"""Download other men's T20 competitions from Cricsheet into data/leagues (not in git), and check every file.

    python3 experiments/leagues_fetch.py
"""
import collections, io, json, os, re, sys, time, urllib.request, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(os.path.dirname(HERE), "data", "leagues")
FILES = "bbl bpl cpl ctc ilt lpl mlc msl npl ntb psl sat sma ssm_male t20s_male".split()
os.makedirs(OUT, exist_ok=True); seen = {}
for f in FILES:
    path = os.path.join(OUT, f + ".zip")
    if not os.path.exists(path):
        for attempt in range(8):
            try:
                req = urllib.request.Request(f"https://cricsheet.org/downloads/{f}_json.zip", headers={"User-Agent": "season-twenty-site"})
                with urllib.request.urlopen(req, timeout=25) as r: data = r.read(60_000_001)
                break
            except OSError as e:
                if attempt == 7: sys.exit(f"{f}: {e}")
                time.sleep(min(4 * 2 ** attempt, 60))
        if len(data) > 60_000_000: sys.exit(f"{f}: far larger than expected")
        zipfile.ZipFile(io.BytesIO(data)).testzip()
        with open(path, "wb") as h: h.write(data)
        time.sleep(1)
    n, odd, years = 0, collections.Counter(), []
    with zipfile.ZipFile(path) as z:
        if z.testzip(): sys.exit(f"{f}: damaged archive")
        for i in z.infolist():
            if i.filename in ("README.txt", "LICENSE.txt"): continue
            if not re.fullmatch(r"(wi_)?\d+\.json", i.filename) or i.file_size > 20_000_000: sys.exit(f"{f}: unexpected file {i.filename!r}")
            m = json.loads(z.read(i))["info"]; n += 1
            if m["gender"] != "male": odd["not men"] += 1
            if m.get("overs") != 20 or m.get("balls_per_over", 6) != 6: odd["not 20 six-ball overs"] += 1
            if "players" not in m: odd["no team lists"] += 1
            if i.filename in seen: odd["also in " + seen[i.filename]] += 1
            seen[i.filename] = f; years.append(m["dates"][0])
    print(f"{f:10} {os.path.getsize(path) / 1e6:5.1f} MB {n:5} matches {min(years)} to {max(years)} {dict(odd) or ''}", flush=True)
print(len(seen), "different matches")
