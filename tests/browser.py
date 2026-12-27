"""Cross-browser tests with Playwright.

    pip install -r tests/requirements.txt && playwright install
    BROWSER=webkit python tests/browser.py        # chromium, firefox, webkit or msedge

Every page error, console error and blocked resource fails the test it happens in.
"""
import json, os, random, re, sys, threading, time, unittest
from playwright.sync_api import sync_playwright, expect

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import serve
from report import Result

NAME = os.environ.get("BROWSER", "chromium")
PAGES = ["index.html", "match.html", "players.html", "team.html", "model.html"]
META = json.load(open(os.path.join(ROOT, "site/data/meta.json"), encoding="utf-8"))
TEAMS, YEARS = list(META["teams"]), META["seasons"]
IDX = json.load(open(os.path.join(ROOT, "site/data/matches.json"), encoding="utf-8"))
MATCH = [dict(zip(IDX["cols"], r)) for r in IDX["rows"]]
HOSTILE = ["<img src=x onerror=window.pwned=1>", "\"><script>window.pwned=1</script>", "javascript:window.pwned=1", "__proto__", "constructor", "toString",
           "../../../etc/passwd", "%00", "%F0%9F%8F%8F", "' OR 1=1 --", "-1", "NaN", "A" * 6000]
WIDTHS = {"small phone": (320, 640), "phone": (390, 844), "phone on its side": (844, 390), "tablet": (820, 1180), "laptop": (1366, 768), "wide": (1920, 1080)}
# Emulated: right screen, touch and browser engine, but not physical hardware.
DEVICES = {"webkit": ["iPhone SE", "iPhone 15", "iPhone 15 Pro Max", "iPad (gen 7)"], "chromium": ["Pixel 7", "Galaxy S9+", "Galaxy Tab S4"]}.get(NAME, [])

# Every chart has been redrawn for the width it now has.
FITTED = """() => [...document.querySelectorAll('main svg[viewBox]')].every(s => !s.parentElement.clientWidth
    || Math.abs(s.getAttribute('viewBox').split(' ')[2] - s.parentElement.clientWidth) <= 1)"""


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = serve.make_server(); threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://localhost:{cls.server.server_address[1]}/"
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(channel="msedge") if NAME == "msedge" else getattr(cls.pw, NAME).launch()

    @classmethod
    def tearDownClass(cls): cls.browser.close(); cls.pw.stop(); cls.server.shutdown()

    def open(self, **opts):
        ctx = self.browser.new_context(**opts); self.addCleanup(ctx.close)
        ctx.route(re.compile(r"^https://fonts\."), lambda r: r.fulfill(status=200, content_type="text/css", body=""))
        page = ctx.new_page(); self.errors = []
        page.on("pageerror", lambda e: self.errors.append(f"page error: {e}"))
        page.on("console", lambda m: m.type == "error" and self.errors.append(f"console: {m.text}"))
        return page

    def visit(self, page, path):
        page.goto(self.base + path); expect(page.locator("html[data-ready]")).to_be_attached(timeout=20000)

    def healthy(self, page, where):
        self.assertEqual(self.errors, [], where)
        self.assertEqual(page.locator(".error").count(), 0, where)
        self.assertIsNone(re.search(r"undefined|NaN|\[object", page.locator("main").inner_text()), where)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, f"{where}: scrolls sideways")

    def test_every_page_at_every_width(self):
        for n, (w, h) in WIDTHS.items():
            page = self.open(viewport={"width": w, "height": h})
            for p in PAGES:
                with self.subTest(size=n, page=p): self.visit(page, p); self.healthy(page, f"{p} on {n}")

    def test_phones_and_tablets(self):
        for d in DEVICES:
            page = self.open(**self.pw.devices[d])
            for p in PAGES:
                with self.subTest(device=d, page=p): self.visit(page, p); self.healthy(page, f"{p} on {d}")
            with self.subTest(device=d, page="touch"):
                self.visit(page, "match.html"); page.locator("#list button").nth(2).tap(); expect(page.locator("#list button").nth(2)).to_have_attribute("aria-current", "true")
                page.locator("#play").tap(); page.wait_for_timeout(600); self.assertNotEqual(page.locator("#scrub").input_value(), "0"); self.healthy(page, d)

    def test_turning_the_phone(self):
        page = self.open(viewport={"width": 390, "height": 844})
        for p in PAGES:
            self.visit(page, p)
            for w, h in ((844, 390), (320, 640), (1366, 768)): page.set_viewport_size({"width": w, "height": h}); page.wait_for_function(FITTED)
            self.healthy(page, f"{p} after resizing")

    def test_every_team(self):
        page = self.open()
        for t in TEAMS:
            with self.subTest(team=t):
                self.visit(page, f"team.html?t={t}")
                for b in page.locator(".foes button, .chips button").all(): b.click()
                self.healthy(page, t)

    def test_unusual_matches(self):
        """All ties, washouts and D/L results, plus the first, last, longest and shortest matches."""
        size = lambda m: sum(s[2] for s in m["scores"]); by = sorted(MATCH, key=size)
        odd = [m for m in MATCH if m["res"].startswith(("Tied", "No result")) or "D/L" in m["res"]] + [MATCH[0], MATCH[-1], by[0], by[-1]]
        self.assertGreater(len(odd), 40); page = self.open()
        for m in odd:
            with self.subTest(match=m["id"]):
                self.visit(page, f"match.html?id={m['id']}")
                shown = page.locator("#sides .big").all_inner_texts()
                self.assertTrue(shown[0].startswith(str(m["scores"][0][0])), (m["id"], shown))
                last = page.locator("#scrub").get_attribute("max")
                for v in ("0", str(int(last) // 2), last): page.locator("#scrub").fill(v)
                self.healthy(page, m["id"])

    def test_hostile_addresses(self):
        page = self.open()
        for h in HOSTILE:
            for p in ("match.html?id=", "team.html?t=", "players.html?m=bowl&b=x&a=", "players.html?m=", "index.html?q="):
                with self.subTest(page=p, value=h[:30]):
                    q = h if h.startswith("%") else page.evaluate("encodeURIComponent", h) if page.url != "about:blank" else "x"
                    self.visit(page, p + q); self.assertIsNone(page.evaluate("window.pwned ?? null")); self.healthy(page, p + h[:30])

    def test_poisoned_data_stays_text(self):
        """Even if a data file were tampered with, names must never run as code."""
        bad = "<img src=x onerror=window.pwned=1>"
        def poison(route):
            body = route.fetch().text().replace("V Kohli", bad).replace("RK Singh", bad).replace("Eden Gardens", bad).replace("MS Dhoni", bad)
            route.fulfill(status=200, content_type="application/json", body=body)
        page = self.open(); page.route(re.compile(r"data/.*\.json"), poison)
        for p in PAGES + ["team.html?t=CSK", "team.html?t=KKR", "players.html?m=bat"]:
            self.visit(page, p); page.wait_for_timeout(150)
            self.assertIsNone(page.evaluate("window.pwned ?? null"), p); self.assertEqual(page.locator("img").count(), 0, p)
        self.assertIn(bad, page.locator("main").inner_text())

    def test_failed_downloads_explain_themselves(self):
        kinds = {"server error": lambda r: r.fulfill(status=500, body="no"), "missing": lambda r: r.fulfill(status=404, body=""),
                 "offline": lambda r: r.abort(), "corrupt": lambda r: r.fulfill(status=200, content_type="application/json", body="{\"seasons\": [")}
        for n, how in kinds.items():
            page = self.open(); page.route(re.compile(r"data/(meta|story|matches|players|teams)\.json"), how)
            for p in PAGES[:3] + ["team.html?t=MI", "model.html"]:
                with self.subTest(kind=n, page=p):
                    page.goto(self.base + p); expect(page.locator(".error")).to_contain_text("did not load", timeout=15000)
                    self.assertEqual([e for e in self.errors if "page error" in e], [])

    def test_recovers_after_a_dropped_connection(self):
        page = self.open(); self.visit(page, "match.html"); down = [True]
        page.route(re.compile(r"balls-2016"), lambda r: r.abort() if down[0] else r.continue_())
        page.locator("#season").select_option("2016"); row = page.locator("#list button").first; row.click()
        expect(page.locator(".error")).to_be_visible(timeout=15000)
        down[0] = False; row.click(); expect(row).to_have_attribute("aria-current", "true", timeout=15000); self.assertEqual(page.locator(".error").count(), 0)

    def test_brief_hiccup_is_invisible(self):
        n = [0]
        def flaky(r):
            n[0] += 1; r.abort() if n[0] < 3 else r.continue_()
        page = self.open(); page.route(re.compile(r"story\.json"), flaky); self.visit(page, "index.html"); self.assertEqual(page.locator(".error").count(), 0); self.assertEqual(n[0], 3)

    def test_fast_clicking_ends_on_the_last_match(self):
        page = self.open(); self.visit(page, "match.html")
        for y in YEARS[::2]:
            page.locator("#season").select_option(str(y)); page.locator("#list button").nth(5).click(no_wait_after=True)
        expect(page.locator("#list button").nth(5)).to_have_attribute("aria-current", "true", timeout=15000)
        want = page.locator("#list button").nth(5).inner_text(); self.assertIn(page.locator("#sides .big").first.inner_text(), want); self.healthy(page, "fast clicking")

    def test_calculator_corners(self):
        page = self.open(); self.visit(page, "index.html")
        for target in ("100", "181", "280"):
            for overs in ("0", "1", "19"):
                for score in ("0", "50", "180"):
                    for w in ("0", "9"):
                        for k, v in (("target", target), ("overs", overs), ("score", score), ("wkts", w)):
                            page.locator(f"#c-{k}").evaluate("(e, v) => { e.value = v; e.dispatchEvent(new Event('input')) }", v)
                        self.assertRegex(page.locator("#calcline").inner_text(), r"^\d+ needed from \d+ balls, \d+ wickets? left: [<>]?\d+% in 2008, [<>]?\d+% in 20\d\d$")
        self.healthy(page, "calculator")

    def test_keyboard_only(self):
        page = self.open(); self.visit(page, "players.html")
        box = page.locator("#ca-i"); box.focus(); page.keyboard.type("bumrah"); page.keyboard.press("Enter"); expect(box).to_have_value("JJ Bumrah")
        box.focus(); page.keyboard.type("zzzz"); page.keyboard.press("ArrowDown"); page.keyboard.press("Enter"); page.keyboard.press("Escape"); expect(box).to_have_value("JJ Bumrah")
        self.healthy(page, "player search"); self.visit(page, "index.html"); page.locator("#tap canvas").focus()
        for k in ("ArrowLeft", "Shift+ArrowLeft", "ArrowRight"): page.keyboard.press(k)
        expect(page.locator(".tip.on")).to_be_visible(); page.evaluate("() => new Promise(done => { addEventListener('scroll', () => requestAnimationFrame(() => done()), { once: true }); scrollBy({ top: scrollY > 60 ? -40 : 40, behavior: 'instant' }) })")
        expect(page.locator(".tip.on")).to_be_visible(); page.keyboard.press("Enter"); page.wait_for_url(re.compile(r"match\.html\?id=\d+")); self.errors.clear()

    def poke(self, page, rng):
        a = rng.random()
        if a < .55:
            els = page.locator("main button:visible, main select:visible, main input:visible"); n = els.count()
            if n: els.nth(rng.randrange(n)).click(timeout=1500, force=True)
        elif a < .7: page.keyboard.type(rng.choice(["kohli", "<b>", "🏏", "   ", "a" * 200, "\\"]))
        elif a < .8: page.keyboard.press(rng.choice(["Enter", "Escape", "ArrowDown", "Tab", "End"]))
        else: page.mouse.move(rng.randrange(1200), rng.randrange(700)); page.mouse.wheel(0, rng.randrange(-900, 900))

    def test_teams_switch_in_place(self):
        page = self.open(); self.visit(page, "team.html")
        page.locator("#rewind").fill("2008"); expect(page.locator(".tcard.notyet h3", has_text="Gujarat Titans")).to_be_visible()
        self.assertRegex(page.locator(".tcard").first.inner_text(), r"1 title\. Won 13 of 16"); page.locator("#rewind").fill(str(YEARS[-1])); self.assertEqual(page.locator(".tcard.notyet").count(), 0)
        page.locator(".tcard", has_text="Mumbai Indians").click(); expect(page.locator("h1")).to_have_text("Mumbai Indians"); expect(page.locator(".sheet")).to_have_count(0); self.assertTrue(page.url.endswith("?t=MI"))
        page.locator(".strip a[aria-label='Chennai Super Kings']").click(); expect(page.locator("h1")).to_have_text("Chennai Super Kings"); expect(page.locator(".strip [aria-current]")).to_have_text("CSK")
        expect(page.locator("#nav")).to_have_css("background-color", "rgb(247, 198, 0)")
        page.go_back(); expect(page.locator("h1")).to_have_text("Mumbai Indians"); page.go_back(); expect(page.locator(".tcard")).to_have_count(len(TEAMS)); self.healthy(page, "switching teams")
        page.locator(".tcard").first.click(); expect(page.locator(".sheet")).to_have_count(0)
        for t in TEAMS[:6]: page.locator(f".strip a[href$='={t}']").click(no_wait_after=True)
        expect(page.locator("h1")).to_have_text(META["teams"][TEAMS[5]]); self.healthy(page, "quick switching")

    def test_playing_the_seasons(self):
        page = self.open(); self.visit(page, "team.html"); page.get_by_role("button", name="Play the seasons").click(); expect(page.locator(".rewind output")).to_have_text("2010", timeout=6000)
        page.get_by_role("button", name="Pause").click(); y = page.locator(".rewind output").inner_text(); page.wait_for_timeout(1000); self.assertEqual(page.locator(".rewind output").inner_text(), y); self.healthy(page, "playing the seasons")

    def test_replay_controls(self):
        page = self.open(); self.visit(page, "match.html?id=1359487"); scrub = page.locator("#scrub")
        page.locator("#big").click(); a = int(scrub.input_value()); page.locator("#big").click(); b = int(scrub.input_value()); self.assertLess(a, b); self.assertLess(b, int(scrub.get_attribute("max")))
        page.evaluate("document.activeElement.blur()"); page.keyboard.press("ArrowRight"); self.assertEqual(int(scrub.input_value()), b + 1); page.keyboard.press("ArrowLeft"); self.assertEqual(int(scrub.input_value()), b)
        expect(page.locator("#play")).to_have_text("Play")
        for _ in range(60): page.locator("#big").click()
        self.assertGreaterEqual(int(scrub.input_value()), 0); page.get_by_role("button", name="Fast").click(); expect(page.get_by_role("button", name="Fast")).to_have_attribute("aria-pressed", "true")
        scrub.fill("0"); page.locator("#play").click(); page.wait_for_timeout(1500); self.assertGreater(int(scrub.input_value()), 3); self.healthy(page, "replay controls")

    def test_opening_picture_by_team(self):
        page = self.open(); self.visit(page, "index.html")
        for t in TEAMS:
            page.locator(f"#only [data-t={t}]").click(); self.assertEqual(page.evaluate("document.querySelector('#tap canvas').width"), sum(t in (m["t1"], m["t2"]) for m in MATCH), t)
        page.locator("#only [data-t=CSK]").click(); expect(page.locator("#only [aria-pressed=true]")).to_have_text("CSK"); page.locator("#tap canvas").focus(); page.keyboard.press("ArrowLeft"); expect(page.locator(".tip.on")).to_contain_text("CSK")
        page.locator("#only button").first.click(); self.assertEqual(page.evaluate("document.querySelector('#tap canvas').width"), len(MATCH)); self.healthy(page, "opening picture")

    def test_team_colours_can_be_read(self):
        """Text on every team colour, in every possible fixture, has at least 4.5 to 1 contrast, and the two sides never look alike."""
        page = self.open(); self.visit(page, "team.html")
        low = page.evaluate("""async () => { const { look, pair, marks } = await import('./js/look.js'), L = look(await (await fetch('data/meta.json')).json()), lin = v => v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
            const lum = c => [1, 3, 5].reduce((a, i, k) => a + [.2126, .7152, .0722][k] * lin(parseInt(c.slice(i, i + 2), 16) / 255), 0), con = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
            const T = Object.keys(L), bad = []; for (const a of T) { if (con(L[a][2], '#fbf8f8') < 4.5) bad.push([a, 'mark']); for (const b of T) { const [p, q] = pair(L[a], L[b]), v = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)); for (const [f, i] of [p, q]) if (con(f, i) < 4.5) bad.push([a, b, f, i]);
                for (const c of marks(L[a], L[b])) if (con(c, '#fbf8f8') < 4.5) bad.push([a, b, 'mark', c]); if (Math.hypot(...v(p[0]).map((x, i) => x - v(q[0])[i])) < 95) bad.push([a, b, 'alike', p[0], q[0]]); } } return bad; }""")
        self.assertEqual(low, [])

    def test_without_motion(self):
        page = self.open(reduced_motion="reduce"); self.visit(page, "team.html"); page.locator("#rewind").fill("2012"); page.locator(".tcard").first.click(); expect(page.locator("h1")).to_have_text("Chennai Super Kings"); self.assertEqual(page.locator(".sheet").count(), 0); self.healthy(page, "without motion")

    def test_small_phones_show_everything(self):
        """Whole player names and one-line scores, even with the longest of each."""
        page = self.open(viewport={"width": 320, "height": 640}); self.visit(page, "players.html")
        longest = max(json.load(open(os.path.join(ROOT, "site/data/players.json"), encoding="utf-8")), key=lambda p: len(p["n"])); box = page.locator("#cb-i")
        box.focus(); box.fill(longest["n"]); page.keyboard.press("Enter"); expect(box).to_have_value(longest["n"])
        self.assertTrue(box.evaluate("e => e.scrollWidth <= e.clientWidth")); self.healthy(page, longest["n"])
        for m in (max(MATCH, key=lambda m: m["scores"][0][0]), MATCH[-1]):
            self.visit(page, f"match.html?id={m['id']}"); page.locator("#scrub").fill(page.locator("#scrub").get_attribute("max"))
            self.assertEqual(page.evaluate("[...document.querySelectorAll('#sides > div')].filter(d => d.scrollWidth > d.clientWidth || [...d.querySelectorAll('.big, .bit, .code')].some(e => e.getClientRects().length > 1 && getComputedStyle(e).display === 'inline')).length"), 0); self.healthy(page, m["id"])

    def test_random_clicking(self):
        """A seeded monkey: clicks, types, scrolls and drags at random on every page."""
        rng = random.Random(20); page = self.open()
        for p in PAGES + ["team.html?t=RCB"]:
            self.visit(page, p); home = page.url.split("?")[0]
            for _ in range(60):
                try: self.poke(page, rng)
                except Exception as e:                 # a click on a link may leave the page halfway through the next step
                    if not re.search(r"Timeout|detached|visible|viewport|navigation|context was destroyed", type(e).__name__ + str(e)): raise
                page.wait_for_load_state()
                if page.url.split("?")[0] != home: self.visit(page, p)
            page.keyboard.press("Escape")
            # WebKit words a download abandoned by leaving the page this way. A page that really failed to load shows .error.
            left = [e for e in self.errors if not (NAME == "webkit" and re.fullmatch(r"page error: \S*/data/\S+ due to access control checks\.", e))]
            self.assertEqual(left, [], p); self.assertEqual(page.locator(".error").count(), 0, p)

    def test_links_and_policy(self):
        page = self.open(); seen = set()
        for p in PAGES + ["team.html?t=MI"]:
            self.visit(page, p)
            seen |= {u.split("?")[0] for u in page.evaluate("[...document.querySelectorAll('a[href]')].map(a => a.href)") if u.startswith(self.base)}
        for u in seen: self.assertEqual(page.request.get(u).status, 200, u)
        page.evaluate("() => { const s = document.createElement('script'); s.textContent = 'window.pwned = 1'; document.body.append(s) }")
        self.assertIsNone(page.evaluate("window.pwned ?? null"), "inline scripts are blocked")

    def test_page_is_quick(self):
        page = self.open(); t = time.time(); self.visit(page, "index.html"); self.assertLess(time.time() - t, 10)


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(resultclass=Result, verbosity=2), warnings="ignore")
