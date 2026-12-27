"""Static and server-level security checks. Standard library only: python3 tests/security.py"""
import glob, html.parser, http.client, io, json, os, re, sys, threading, unittest, unittest.mock, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import fetch, serve

read = lambda f: open(f, encoding="utf-8").read()
PAGES = [f for f in glob.glob(os.path.join(ROOT, "site", "*.html"))]
SCRIPTS = glob.glob(os.path.join(ROOT, "site", "js", "*.js"))


class Markup(html.parser.HTMLParser):
    """Collects inline scripts, scripts that are not our own files, and on... attributes."""
    def __init__(self): super().__init__(); self.found, self.inside = [], False
    def handle_starttag(self, tag, attrs):
        self.found += [f"{tag} {k}" for k, _ in attrs if k.startswith("on")]
        if tag == "script":
            self.inside = True; src = dict(attrs).get("src")
            if src and not re.fullmatch(r"js/[a-z]+\.js", src): self.found.append(f"script {src}")
    def handle_endtag(self, tag):
        if tag == "script": self.inside = False
    def handle_data(self, data):
        if self.inside and data.strip(): self.found.append("inline script")


def unsafe_markup(text):
    p = Markup(); p.feed(text); p.close(); return p.found


class Source(unittest.TestCase):
    def test_no_way_to_turn_text_into_code(self):
        bad = r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function|srcdoc|createContextualFragment|DOMParser|javascript:"
        for f in SCRIPTS: self.assertIsNone(re.search(bad, read(f)), f)

    def test_every_page_has_a_strict_policy(self):
        for f in PAGES:
            csp = re.search(r'Content-Security-Policy" content="([^"]+)"', read(f))
            self.assertTrue(csp, f); csp = csp[1]
            self.assertIn("default-src 'none'", csp); self.assertIn("base-uri 'none'", csp); self.assertIn("form-action 'none'", csp)
            script = re.search(r"script-src ([^;]+)", csp)
            if script: self.assertEqual(script[1].strip(), "'self'", f)

    def test_no_inline_or_third_party_scripts(self):
        for f in PAGES: self.assertEqual(unsafe_markup(read(f)), [], f)

    def test_unsafe_markup_is_noticed(self):
        for bad in ("<script>x()</script>", "<SCRIPT>x()</SCRIPT >", "<script src='https://other.example/a.js'></script>", "<script\nsrc=//other.example/a.js></script>",
                    "<img src=x onerror=x()>", "<IMG SRC=x\nOnError = 'x()'>", "<svg/onload=x()>", "<script src='js/story.js'>x()</script>"):
            self.assertTrue(unsafe_markup(bad), bad)
        self.assertEqual(unsafe_markup('<script type="module" src="js/story.js"></script><p class="on">one</p>'), [])

    def test_nothing_is_stored_or_sent(self):
        for f in SCRIPTS: self.assertIsNone(re.search(r"localStorage|sessionStorage|document\.cookie|sendBeacon|XMLHttpRequest|WebSocket", read(f)), f)

    def test_ci_actions_are_pinned(self):
        for f in glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")):
            for use in re.findall(r"uses:\s*(\S+)", read(f)): self.assertTrue(use.startswith("./") or re.search(r"@[0-9a-f]{40}$", use), (f, use))

    def test_no_secrets_or_personal_paths(self):
        bad = re.compile(r"/Users/\w|gh[pousr]_\w{20}|sk-[A-Za-z0-9-]{20}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY|[\w.]+@gmail\.com")
        for d, dirs, files in os.walk(ROOT):
            dirs[:] = [x for x in dirs if x not in (".git", ".venv", "raw", "__pycache__", ".claude", "node_modules")]
            for n in files:
                if n.endswith((".py", ".js", ".html", ".css", ".md", ".yml", ".json", ".txt", ".command", ".bat")) and n != "security.py":
                    self.assertIsNone(bad.search(read(os.path.join(d, n))), n)


class Download(unittest.TestCase):
    """A bad download must never replace good data."""
    GOOD = {"info": {"dates": ["2027-04-01"], "teams": ["A", "B"]}, "innings": []}

    def pack(self, files):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n, m in files.items(): z.writestr(n, m if isinstance(m, str) else json.dumps(m))
        return b.getvalue()

    def test_accepts_new_matches(self):
        old = {f"{i}.json": self.GOOD for i in range(9)}; self.assertIsNone(fetch.accept(self.pack(old), self.pack({**old, "10.json": self.GOOD, "README.txt": "x"})))

    def test_refuses_bad_archives(self):
        old = {f"{i}.json": self.GOOD for i in range(9)}; ok = self.pack(old)
        for n, bad in {"web page": b"<html>busy</html>", "empty": b"", "cut short": ok[:len(ok) // 2], "no matches": self.pack({}), "broken file": self.pack({**old, "10.json": "{"}), "odd path": self.pack({**old, "../x.json": self.GOOD}),
                       "wrong shape": self.pack({**old, "10.json": {"info": {}}}), "one team": self.pack({**old, "10.json": {"info": {"dates": ["2027-04-01"], "teams": ["A"]}, "innings": []}})}.items():
            with self.subTest(n): self.assertTrue(fetch.accept(ok, bad))

    def test_tries_again_after_a_broken_download(self):
        good = self.pack({"1.json": self.GOOD})
        def reply(what):
            r = unittest.mock.MagicMock(); r.__enter__.return_value.read.side_effect = what if isinstance(what, Exception) else [what]; return r
        tries = [reply(http.client.IncompleteRead(b"")), reply(b"<html>busy</html>"), reply(good[:len(good) // 2]), reply(good)]
        with unittest.mock.patch("urllib.request.urlopen", side_effect=tries), unittest.mock.patch("time.sleep") as wait:
            self.assertEqual(fetch.download(), good); self.assertEqual(wait.call_count, 3)
        with unittest.mock.patch("urllib.request.urlopen", side_effect=lambda *a, **k: reply(b"<html>busy</html>")), unittest.mock.patch("time.sleep"):
            with self.assertRaises(SystemExit): fetch.download()


class LocalServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = serve.make_server(); cls.port = cls.s.server_address[1]
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.s.shutdown(); cls.s.server_close()

    def ask(self, path, method="GET"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5); c.request(method, path); r = c.getresponse(); body = r.read(); c.close()
        return r, body

    def test_file_types_and_headers(self):
        for path, kind in (("/", "text/html"), ("/js/lib.js", "text/javascript"), ("/css/site.css", "text/css"), ("/data/story.json", "application/json")):
            r, _ = self.ask(path); self.assertEqual(r.status, 200, path); self.assertTrue(r.getheader("Content-Type").startswith(kind), path)
            self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff"); self.assertEqual(r.getheader("X-Frame-Options"), "DENY")

    def test_cannot_leave_the_site_folder(self):
        for p in ("/../README.md", "/..%2fREADME.md", "/%2e%2e/%2e%2e/etc/passwd", "/....//README.md", "/..%5c..%5cREADME.md", "/js/../../serve.py", "//etc/passwd", "/%00", "/data/", "/js/"):
            r, body = self.ask(p); self.assertEqual(r.status, 404, p); self.assertNotIn(b"Season Twenty\n", body)

    def test_odd_requests_do_not_kill_it(self):
        for m, p in (("POST", "/"), ("DELETE", "/index.html"), ("GET", "/" + "a" * 60000), ("GET", "/?" + "x=%ff&" * 500)):
            self.ask(p, m) if len(p) < 60000 else self.assertGreaterEqual(self.ask(p, m)[0].status, 400)
        self.assertEqual(self.ask("/")[0].status, 200)

    def test_only_listens_locally(self): self.assertEqual(self.s.server_address[0], "127.0.0.1")

    def test_many_requests_at_once(self):
        got = []; ts = [threading.Thread(target=lambda: got.append(self.ask("/data/story.json")[0].status)) for _ in range(60)]
        [t.start() for t in ts]; [t.join() for t in ts]; self.assertEqual(got, [200] * 60)


if __name__ == "__main__":
    from report import Result
    unittest.main(testRunner=unittest.TextTestRunner(resultclass=Result), warnings="ignore")
