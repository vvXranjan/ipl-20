"""Build the whole site as it would look during a future season, then run the data tests on it.

    python tests/simulate.py early|middle|later OUTPUT_FOLDER

early   IPL 2027 has two matches, and the first was washed out after two overs
middle  IPL 2027 has 40 matches, one team has a name nobody has seen before
later   IPL 2027 is finished and IPL 2028 has five matches
Future matches are copies of 2026 ones with new dates, so no result here means anything.
"""
import copy, json, os, shutil, subprocess, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = {"early": [(2027, 2)], "middle": [(2027, 40)], "later": [(2027, None), (2028, 5)]}
which, out = sys.argv[1], os.path.abspath(sys.argv[2])

shutil.copytree(ROOT, out, ignore=shutil.ignore_patterns(".git", ".venv", "raw", "cache.pkl", "__pycache__", "docs"))
archive = os.path.join(out, "data", "ipl_json.zip")
with zipfile.ZipFile(archive) as z: old = {n: json.loads(z.read(n)) for n in z.namelist() if n.endswith(".json")}
base = sorted((m for m in old.values() if m["info"]["dates"][0].startswith("2026")), key=lambda m: (m["info"]["dates"][0], m["info"]["event"].get("match_number", 999)))
with zipfile.ZipFile(archive, "a", zipfile.ZIP_DEFLATED) as z:
    for year, count in PLAN[which]:
        for i, m in enumerate(base[:count]):
            m = copy.deepcopy(m); m["info"]["dates"] = [f"{year}{d[4:]}" for d in m["info"]["dates"]]
            if which == "early" and i == 0:
                m["innings"] = [dict(m["innings"][0], overs=m["innings"][0]["overs"][:2])]
                m["info"]["outcome"] = {"result": "no result"}; m["info"].pop("player_of_match", None)
            text = json.dumps(m)
            if which == "middle": text = text.replace("Gujarat Titans", "Goa <b>Falcons</b>")
            z.writestr(f"{year}{i:05d}.json", text)
for step in ("pipeline/train.py", "pipeline/build.py", "tests/model_test.py", "tests/run.py", "tests/security.py"):
    print(f"--- {step}", flush=True)
    subprocess.run([sys.executable, step], cwd=out, check=True, stdout=None if "train" in step else subprocess.DEVNULL)
with open(os.path.join(out, "site/data/meta.json"), encoding="utf-8") as f: print({k: v for k, v in json.load(f).items() if k != "teams"})
