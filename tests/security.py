"""Static and server-level security checks. Standard library only: python3 tests/security.py"""
import glob, http.client, os, re, sys, threading, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import serve

read = lambda f: open(f, encoding="utf-8").read()
PAGES = [f for f in glob.glob(os.path.join(ROOT, "site", "*.html"))]
SCRIPTS = glob.glob(os.path.join(ROOT, "site", "js", "*.js"))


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
        for f in PAGES:
            for attrs, body in re.findall(r"<script([^>]*)>(.*?)</script>", read(f), re.S):
                self.assertEqual(body.strip(), "", f)
                self.assertRegex(attrs, r'src="js/[a-z]+\.js"')
            self.assertIsNone(re.search(r"<[^>]+\son[a-z]+=", read(f)), f)

    def test_nothing_is_stored_or_sent(self):
        for f in SCRIPTS: self.assertIsNone(re.search(r"localStorage|sessionStorage|document\.cookie|sendBeacon|XMLHttpRequest|WebSocket", read(f)), f)

    def test_ci_actions_are_pinned(self):
        for f in glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")):
            for use in re.findall(r"uses:\s*(\S+)", read(f)): self.assertRegex(use, r"@[0-9a-f]{40}$", f)

    def test_no_secrets_or_personal_paths(self):
        bad = re.compile(r"/Users/\w|gh[pousr]_\w{20}|sk-[A-Za-z0-9-]{20}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY|[\w.]+@gmail\.com")
        for d, dirs, files in os.walk(ROOT):
            dirs[:] = [x for x in dirs if x not in (".git", ".venv", "raw", "__pycache__", ".claude", "node_modules")]
            for n in files:
                if n.endswith((".py", ".js", ".html", ".css", ".md", ".yml", ".json", ".txt", ".command", ".bat")) and n != "security.py":
                    self.assertIsNone(bad.search(read(os.path.join(d, n))), n)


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
    unittest.main(warnings="ignore")
