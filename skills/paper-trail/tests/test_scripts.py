import contextlib, io, json, os, struct, subprocess, sys, tempfile, time, unittest, zlib
from pathlib import Path
ROOT = Path(__file__).parents[1]; sys.path.insert(0, str(ROOT / "scripts"))
import archive_apis, audit, blind, loc, log, ocr_pdfs, turns, uncertain

class Scripts(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.old = os.getcwd(); os.chdir(self.d.name)
    def tearDown(self): os.chdir(self.old); self.d.cleanup()
    def out(self, f, args):
        b = io.StringIO()
        with contextlib.redirect_stdout(b): f(args)
        return b.getvalue()
    def test_none_needs_control(self):
        a = ["search", "Town", "deaths", "1820-1825", "--read", "index R", "--for", "X", "--result", "none"]
        with self.assertRaises(SystemExit): log.main(a)
        self.assertFalse(Path("research-log").exists())
        self.out(log.main, a + ["--control", "Y"])
        self.assertIn("1 searches", self.out(log.main, ["seen", "town", "1822"]))
        self.assertIn("0 searches", self.out(log.main, ["seen", "town", "1830"]))
    def test_pages(self):
        self.out(log.main, ["read", "Town 1820", "34", "nothing for us"])
        self.assertIn("1 pages", self.out(log.main, ["seen", "Town"]))
    def test_audit(self):
        people, fams = audit.load(ROOT / "examples/invented.ged")
        gen, links, weak, bad = audit.audit(people, fams, "@I1@")
        self.assertEqual((len(gen), len(links)), (4, 3))
        self.assertEqual([(w[1], w[2]) for w in weak], [("@I1@", "@I3@"), ("@I2@", "@I4@")])  # same register, other act
        self.assertEqual(bad, ["Bruno Example born 1890, after Dino Example died 1885"])
    def test_audit_loop_ends(self):
        P = {k: {"name": k, "sex": "", "famc": [f], "src": []} for k, f in (("a", "f"), ("b", "g"))}
        F = {"f": {"par": ["b"], "sex": {}, "src": []}, "g": {"par": ["a"], "sex": {}, "src": []}}
        self.assertEqual(len(audit.audit(P, F, "a")[3]), 2)
    def test_blind(self):
        ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
        png = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)) + ch(b"tEXt", b"Title\0secret") + ch(b"IDAT", zlib.compress(b"\0\0")) + ch(b"IEND", b"")
        jpg = b"\xff\xd8\xff\xe1\x00\x08secret\xff\xfe\x00\x08secret\xff\xda\x00\x02data\xff\xd9"
        Path("name.png").write_bytes(png); Path("other.jpg").write_bytes(jpg)
        with self.assertRaises(SystemExit): blind.main(["set", "name.png", "--key", "set/key.json"])
        self.out(blind.main, ["set", "name.png", "other.jpg", "--key", "key.json"])
        self.assertEqual({Path(f).stem for f in os.listdir("set")}, {"01", "02"})
        for f in Path("set").iterdir(): self.assertNotIn(b"secret", f.read_bytes())
        self.assertEqual(set(json.loads(Path("key.json").read_text()).values()), {"name.png", "other.jpg"})

    def test_turns_do_not_overlap(self):
        job = "import time;t=time.time();time.sleep(.3);print(t,time.time())"
        cmd = [sys.executable, str(ROOT / "scripts/turns.py"), "run", "a.example", "--gap", "0.3", "--", sys.executable, "-c", job]
        ps = [subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) for _ in range(3)]
        spans = sorted(tuple(map(float, p.communicate(timeout=30)[0].split())) for p in ps)
        for (_, end), (start, _) in zip(spans, spans[1:]): self.assertGreaterEqual(start - end, 0.25)
    def test_refusals_close_the_site(self):
        run = ["run", "a.example", "--gap", "0", "--", sys.executable, "-c", "raise SystemExit(3)"]
        self.assertEqual(turns.main(run), 3)
        self.out(turns.main, ["refused", "a.example", "--why", "429"])
        with self.assertRaises(SystemExit) as e: turns.main(run)
        self.assertIn("closed until", str(e.exception))
        self.assertEqual(turns.main(["run", "b.example", "--gap", "0", "--", sys.executable, "-c", ""]), 0)
        self.assertIn("until the person", self.out(turns.main, ["refused", "a.example", "--why", "429"]))
        with self.assertRaises(SystemExit) as e: turns.main(run)
        self.assertIn("refused twice", str(e.exception))
        self.out(turns.main, ["clear", "a.example"]); self.assertEqual(turns.main(run), 3)
    def test_refusal_during_a_run_is_kept(self):
        t = str(ROOT / "scripts/turns.py")
        self.out(turns.main, ["run", "a.example", "--gap", "0", "--", sys.executable, t, "refused", "a.example", "--why", "403"])
        with self.assertRaises(SystemExit): turns.main(["status", "a.example"])
    def test_links_in_docs_exist(self):
        import re
        for f in [ROOT / "SKILL.md", ROOT / "README.md", *ROOT.glob("references/*.md")]:
            for l in re.findall(r"\]\((?!https?:|#)([^)#]+)", f.read_text()): self.assertTrue((f.parent / l).exists(), f"{f.name}: {l}")

    def test_dead_end_tactic_and_check(self):
        self.out(log.main, ["dead-end", "Mollo", "Gaetano b. 1856", "--archive", "Rotterdam", "--control", "target b. 1848", "--summary", "wrong town"])
        self.out(log.main, ["tactic", "Atrani", "Indexes sit at front pp. 2-9"])
        seen_mollo = self.out(log.main, ["seen", "Mollo"])
        self.assertIn("1 ruled-out candidates", seen_mollo)
        self.assertIn("wrong town", seen_mollo)
        self.assertIn("1 archive tactics", self.out(log.main, ["seen", "Atrani"]))
        # Magic-byte & secret leak check
        Path("clean.txt").write_text("Bonifati 1823 marriage act.\n", encoding="utf-8")
        self.assertEqual(self.out(log.main, ["check"]).strip(), "ok")
        Path("spoof.jpg").write_text("<html>403 Forbidden</html>", encoding="utf-8")
        with self.assertRaises(SystemExit): log.main(["check"])
        Path("spoof.jpg").unlink()
        Path("leak.txt").write_text("token ghp_1234567890abcdefghij12345\n", encoding="utf-8")
        with self.assertRaises(SystemExit): log.main(["check"])

    def test_turns_list_and_hard_lock(self):
        self.assertIn("no sites", self.out(turns.main, ["list"]))
        self.out(turns.main, ["refused", "familysearch.org", "--why", "human-only", "--hard"])
        self.assertIn("familysearch.org: human-only", self.out(turns.main, ["list"]))
        with self.assertRaises(SystemExit): turns.main(["status", "familysearch.org"])
        with self.assertRaises(SystemExit): turns.main(["clear", "familysearch.org"])
        self.out(turns.main, ["clear", "familysearch.org", "--force"])
        self.assertEqual(self.out(turns.main, ["status", "familysearch.org"]).strip(), "open")

    def test_uncertain_queue_and_sheet(self):
        with self.assertRaises(SystemExit):
            uncertain.main(["add", "VR10", "scan.png", "--line", "born at Kampen"])
        self.out(uncertain.main, ["add", "VR10", "scan.png", "--line", "born at [?Kampen] to [Miller|Muller]", "--readings", "Kampen|Kemp", "--note", "faded ink"])
        self.assertIn("OPEN VR10", self.out(uncertain.main, ["list"]))
        self.out(uncertain.main, ["sheet"])
        sheet = Path("research-log/uncertain-review.html").read_text(encoding="utf-8")
        self.assertIn("[?Kampen]", sheet)
        self.assertIn("--reading &quot;Kampen&quot;", sheet)
        self.assertIn("--reading &quot;Kemp&quot;", sheet)
        self.out(uncertain.main, ["resolve", "U001", "--reading", "Kampen", "--verdict", "confirmed", "--by", "person"])
        self.assertIn("No open items.", self.out(uncertain.main, ["list"]))
        self.assertIn("RESOLVED (confirmed)", self.out(uncertain.main, ["list", "--status", "resolved"]))

    def test_archive_apis_and_loc_respect_turns_and_redact(self):
        Path(".env").write_text("EUROPEANA_API_KEY=secret_eur_12345\nLOC_USER_AGENT=me@example.com secret_tok\n", encoding="utf-8")
        doc = json.loads(self.out(archive_apis.main, ["doctor"]))
        self.assertEqual(doc["configured_count"], 2)
        self.assertNotIn("secret_eur_12345", json.dumps(doc))
        self.assertNotIn("secret_tok", json.dumps(doc))
        # Turns lock blocks archive_apis & loc cleanly
        self.out(turns.main, ["refused", "api.europeana.eu", "--why", "429"])
        self.assertIsNotNone(archive_apis.coord_host_lock_reason("api.europeana.eu"))
        self.out(turns.main, ["refused", "www.loc.gov", "--why", "cf", "--hard"])
        self.assertIsNotNone(loc.turns_lock_reason("www.loc.gov"))
        # Hidden CloudFront 200 refusal trips breaker in archive_apis
        def fake_cf_200(url, **kwargs):
            return 200, {"x-cache": "Error from cloudfront"}, b"<html>NARA</html>"
        rc = archive_apis.main(["nara", "--query", "test", "--fallback-v3"], transport=fake_cf_200, clock=lambda: 1000.0, sleeper=lambda _: None)
        self.assertEqual(rc, 2)
        # ocr_pdfs dry-run lists PDFs without requiring ocrmypdf
        Path("sample.pdf").write_bytes(b"%PDF-1.4\n")
        self.assertIn("Would OCR: sample.pdf", self.out(ocr_pdfs.main, ["--dry-run", "sample.pdf"]))

if __name__ == "__main__": unittest.main()
