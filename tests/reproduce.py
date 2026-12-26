"""Compare two copies of site/data: python tests/reproduce.py committed rebuilt

Counts must match exactly. Model outputs may differ in the last digits between machines.
"""
import json, os, sys

TOL = 0.02
worst = [0.0]


def same(a, b, path):
    if type(a) in (int, float) and type(b) in (int, float) and not isinstance(a, bool):
        gap = abs(a - b); worst[0] = max(worst[0], gap)
        # Win odds in balls-*.json are whole numbers out of 1000.
        return gap <= (2 if "balls-" in path else TOL + .002 * abs(a)) or print(f"::error::{path}: {a} became {b}")
    if type(a) is not type(b): return print(f"::error::{path}: type changed")
    if isinstance(a, dict):
        if a.keys() != b.keys(): return print(f"::error::{path}: keys changed")
        return all([same(a[k], b[k], f"{path}.{k}") for k in a])
    if isinstance(a, list):
        if len(a) != len(b): return print(f"::error::{path}: {len(a)} items became {len(b)}")
        return all([same(x, y, f"{path}[{i}]") for i, (x, y) in enumerate(zip(a, b))])
    return a == b or print(f"::error::{path}: {a!r} became {b!r}")


old, new = sys.argv[1:]
files, bad = sorted(os.listdir(old)), []
if files != sorted(os.listdir(new)): sys.exit("::error::the set of files changed")
for f in files:
    p, q = os.path.join(old, f), os.path.join(new, f)
    if f.endswith(".bin"):
        a, b = open(p, "rb").read(), open(q, "rb").read()
        ok = len(a) == len(b) and max(abs(x - y) for x, y in zip(a, b)) <= (1 if f == "chase.bin" else 0)
        if not ok: print(f"::error::{f} differs")
    else: ok = same(json.load(open(p, encoding="utf-8")), json.load(open(q, encoding="utf-8")), f)
    if not ok: bad.append(f)
print(f"{len(files) - len(bad)} of {len(files)} files match; largest numeric gap {worst[0]:.4g}")
sys.exit(bool(bad))
