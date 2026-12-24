"""Unit tests for check_llms.py (standard library only).

Run:  python3 -m unittest discover -s tests -v
"""
import json
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import check_llms  # noqa: E402

SCRIPT = os.path.join(ROOT, "check_llms.py")
SAMPLES = os.path.join(ROOT, "samples")


def sample(name):
    return os.path.join(SAMPLES, name)


def run_cli(*args, stdin_text=None):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, SCRIPT, *args],
        input=stdin_text, capture_output=True, text=True,
        encoding="utf-8", errors="replace", env=env, timeout=60,
    )


def evaluate(target):
    return check_llms.run_checks(check_llms.load_source(target, 5.0))


class _BaseHandler(BaseHTTPRequestHandler):
    llms_available = True

    def _send(self, code, ctype, body):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # keep test output clean
        pass

    def do_GET(self):
        if self.path == "/llms.txt" and self.llms_available:
            with open(sample("llms-good.txt"), "rb") as fh:
                self._send(200, "text/plain; charset=utf-8", fh.read())
        elif self.path == "/":
            with open(sample("page-good.html"), "rb") as fh:
                self._send(200, "text/html; charset=utf-8", fh.read())
        else:
            self._send(404, "text/plain; charset=utf-8", b"not found")


class _NoLlmsHandler(_BaseHandler):
    llms_available = False


def start_server(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


class SampleTests(unittest.TestCase):
    def test_good_llms_txt_scores_100(self):
        checks, passed, score, grade, _ = evaluate(sample("llms-good.txt"))
        self.assertEqual(score, 100)
        self.assertEqual(passed, 5)
        self.assertEqual(grade, "A")
        self.assertTrue(all(c["passed"] for c in checks))

    def test_weak_llms_txt_scores_20(self):
        checks, passed, score, grade, _ = evaluate(sample("llms-weak.txt"))
        self.assertEqual(score, 20)
        self.assertEqual(grade, "F")
        by_id = {c["id"]: c for c in checks}
        self.assertTrue(by_id[1]["passed"])
        for cid in (2, 3, 4, 5):
            self.assertFalse(by_id[cid]["passed"], cid)

    def test_good_html_page_scores_100_and_notes_llms_link(self):
        src = check_llms.load_source(sample("page-good.html"), 5.0)
        self.assertEqual(src.kind, "html")
        self.assertIn("llms.txt <link>", src.note)
        _, _, score, grade, _ = check_llms.run_checks(src)
        self.assertEqual(score, 100)
        self.assertEqual(grade, "A")

    def test_weak_html_page_has_no_headings(self):
        checks, _, score, _, _ = evaluate(sample("page-weak.html"))
        by_id = {c["id"]: c for c in checks}
        self.assertFalse(by_id[5]["passed"])
        self.assertLessEqual(score, 40)

    def test_multiple_h1_fails_heading_check(self):
        src = check_llms.Source(
            "# One\n\n## Section\n\n# Two\n", "t", "text"
        )
        checks, _, _, _, _ = check_llms.run_checks(src)
        c5 = [c for c in checks if c["id"] == 5][0]
        self.assertFalse(c5["passed"])
        self.assertIn("multiple H1", c5["detail"])

    def test_only_std_library_imports(self):
        with open(SCRIPT, encoding="utf-8") as fh:
            code = fh.read()
        for banned in ("import requests", "import httpx", "import bs4", "from bs4"):
            self.assertNotIn(banned, code)


class CliTests(unittest.TestCase):
    def test_json_output_is_valid(self):
        proc = run_cli(sample("llms-good.txt"), "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["score"], 100)
        self.assertEqual(len(data["checks"]), 5)
        self.assertEqual(data["tool"], "korea-llms-txt-checker")

    def test_text_output_has_score_and_footer(self):
        proc = run_cli(sample("llms-good.txt"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Score: 100 / 100", proc.stdout)
        self.assertIn("gyubinh.gumroad.com/l/korea-ai-agent-readiness-kit", proc.stdout)
        self.assertIn("github.com/gyubinh001/korea-llms-txt-checker", proc.stdout)

    def test_no_footer_hides_links(self):
        proc = run_cli(sample("llms-good.txt"), "--no-footer")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("gumroad.com", proc.stdout)

    def test_min_score_exit_code(self):
        self.assertEqual(run_cli(sample("llms-weak.txt"), "--min-score", "60").returncode, 1)
        self.assertEqual(run_cli(sample("llms-weak.txt"), "--min-score", "20").returncode, 0)

    def test_stdin_input(self):
        with open(sample("llms-good.txt"), encoding="utf-8") as fh:
            text = fh.read()
        proc = run_cli("-", "--json", stdin_text=text)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["score"], 100)

    def test_missing_file_exits_1(self):
        proc = run_cli(os.path.join(SAMPLES, "does-not-exist.txt"))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("error:", proc.stderr)


class UrlTests(unittest.TestCase):
    def _server(self, handler):
        try:
            server, base = start_server(handler)
        except OSError as exc:  # pragma: no cover - sandbox without localhost
            self.skipTest(f"cannot bind localhost: {exc}")
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server, base

    def test_root_url_uses_llms_txt(self):
        server, base = self._server(_BaseHandler)
        self.addCleanup(server.shutdown)
        src = check_llms.load_source(base + "/", 5.0)
        self.assertTrue(src.label.endswith("/llms.txt"))
        _, _, score, grade, _ = check_llms.run_checks(src)
        self.assertEqual(score, 100)
        self.assertEqual(grade, "A")

    def test_root_url_falls_back_to_homepage_html(self):
        server, base = self._server(_NoLlmsHandler)
        self.addCleanup(server.shutdown)
        src = check_llms.load_source(base + "/", 5.0)
        self.assertFalse(src.llms_found)
        self.assertIn("HTTP 404", src.note)
        checks, _, score, _, _ = check_llms.run_checks(src)
        self.assertFalse(checks[0]["passed"])   # llms.txt itself was not found
        self.assertGreaterEqual(score, 60)      # the HTML page still gets scored

    def test_direct_404_exits_1(self):
        server, base = self._server(_BaseHandler)
        self.addCleanup(server.shutdown)
        proc = run_cli(base + "/missing.txt")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("HTTP 404", proc.stderr)


if __name__ == "__main__":
    unittest.main()
