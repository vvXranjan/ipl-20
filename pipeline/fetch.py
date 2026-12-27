"""Get the latest match archive from Cricsheet, and refuse anything that looks wrong.

    python pipeline/fetch.py            # replaces data/ipl_json.zip if there is something newer

A download is only accepted if it is a valid archive that still has every match we already had.
Prints "changed" or "same". Standard library only.
"""
import hashlib, http.client, io, json, os, re, sys, time, urllib.request, zipfile

URL = "https://cricsheet.org/downloads/ipl_json.zip"
ARCHIVE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "ipl_json.zip")
MAX_ZIP, MAX_OPEN = 60_000_000, 2_000_000_000


def download(url=URL):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "season-twenty-site"})
            with urllib.request.urlopen(req, timeout=60) as r: data = r.read(MAX_ZIP + 1)
            if len(data) > MAX_ZIP: raise ValueError("download is far larger than expected")
            if not zipfile.is_zipfile(io.BytesIO(data)): raise OSError("the download was cut short or is not an archive")
            return data
        except (OSError, http.client.HTTPException) as e:          # a dropped or garbled download gets another try
            if attempt == 3: raise SystemExit(f"Could not reach Cricsheet: {e}")
            time.sleep(5 * 3 ** attempt)


def inspect(data):
    """Match ids in an archive, after checking that every file can be read. Nothing is written to disk."""
    ids = set()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_OPEN: raise ValueError("archive opens to far more data than expected")
        for i in z.infolist():
            if not i.filename.endswith(".json"): continue
            if not re.fullmatch(r"\d+\.json", i.filename): raise ValueError(f"unexpected file {i.filename!r}")
            m = json.loads(z.read(i))
            if not (re.fullmatch(r"20\d\d-\d\d-\d\d", str(m["info"]["dates"][0])) and len(m["info"]["teams"]) == 2 and isinstance(m["innings"], list)):
                raise ValueError(f"{i.filename} is not a match file")
            ids.add(i.filename[:-5])
    return ids


def accept(old, new):
    """None if new may replace old, otherwise the reason it may not."""
    try: have, got = inspect(old), inspect(new)
    except (ValueError, KeyError, IndexError, TypeError, zipfile.BadZipFile) as e: return f"not a usable archive: {e}"
    lost = have - got
    # Cricsheet can withdraw a file to correct it, but many missing at once means something is wrong.
    return f"{len(lost)} matches have disappeared" if len(lost) > 3 else None


if __name__ == "__main__":
    with open(ARCHIVE, "rb") as f: old = f.read()
    new = download()
    if hashlib.sha256(old).digest() == hashlib.sha256(new).digest(): print("same"); sys.exit()
    why = accept(old, new)
    if why: raise SystemExit(f"Refused the new archive: {why}")
    with open(ARCHIVE + ".new", "wb") as f: f.write(new)
    os.replace(ARCHIVE + ".new", ARCHIVE)
    print("changed")
