"""OPERATION DARKROOM tests T01-T30. Offline: local fixtures and a 127.0.0.1 test server only."""
from __future__ import annotations

import hashlib
import http.server
import io
import json
import re
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

from scripts.darkroom import calibration as cal
from scripts.darkroom import core, gallery
from scripts.darkroom.fetch import Downloader
from scripts.darkroom.run_darkroom import build_plan

REPO = Path(__file__).resolve().parents[1]
try:
    from PIL import Image, ImageDraw
except Exception:  # pragma: no cover
    Image = None


def jpeg(w=64, h=48, color=(200, 30, 30), shape=None) -> bytes:
    im = Image.new("RGB", (w, h), color)
    if shape:
        ImageDraw.Draw(im).rectangle(shape, fill=(10, 10, 10))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=90)
    return b.getvalue()


def png(w=64, h=48) -> bytes:
    b = io.BytesIO()
    Image.new("RGBA", (w, h), (0, 0, 0, 0)).save(b, "PNG")
    return b.getvalue()


def payload(md_body: str) -> bytes:
    return ("# Submission\n\n## Raw sanitized response\n" + md_body + "\n").encode()


ROUTES: dict[str, tuple] = {}
HITS: dict[str, int] = {}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def do_GET(self):
        HITS[self.path] = HITS.get(self.path, 0) + 1
        r = ROUTES.get(self.path)
        if callable(r):
            r = r(HITS[self.path])
        if r is None:
            r = (404, {}, b"nope")
        code, headers, body = r
        self.send_response(code)
        for k, v in headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@unittest.skipIf(Image is None, "Pillow required")
class Darkroom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        ROUTES.clear()
        HITS.clear()
        ROUTES["/robots.txt"] = (200, {}, b"User-agent: *\nDisallow: /private/\n")
        self.tmp = Path(tempfile.mkdtemp())
        self.sleeps: list[float] = []

    def dl(self, **kw):
        kw.setdefault("host_delay", 0)
        kw.setdefault("backoff", 0.01)
        return Downloader(self.tmp / "o", self.tmp / "q", self.tmp / "cp.json", sleep=self.sleeps.append, **kw)

    # ---- NEXUS intake
    def test_01_nexus_sha_contract(self):
        raw = payload("````text\nhello\n````")
        declared = hashlib.sha256(raw[raw.index(b"## Raw sanitized response") + 25:].strip()).hexdigest()
        self.assertTrue(core.verify_nexus_sha(raw, declared))
        # equivalent formulation: fence line to EOF minus final byte
        self.assertEqual(hashlib.sha256(raw[raw.index(b"````"):-1]).hexdigest(), declared)

    def test_02_nexus_sha_mismatch_detected(self):
        self.assertFalse(core.verify_nexus_sha(payload("x"), "0" * 64))
        with self.assertRaises(ValueError):
            core.nexus_payload(b"no heading")

    def test_03_candidate_extraction_keeps_claims_verbatim(self):
        text = '```json\n{"assets":[{"manufacturer":"Kia","model":"EV3","trim_applicability":"Air",' \
               '"viewing_angle":"FRONT_LEFT","direct_image_url":"https://upload.wikimedia.org/wikipedia/commons/a/ab/X.jpg"}]}\n```' \
               "\nsee https://example.org/page."
        c = {x["url"]: x for x in core.extract_candidates(text)}
        x = c["https://upload.wikimedia.org/wikipedia/commons/a/ab/X.jpg"]
        self.assertEqual(x["hints"]["trim"], "Air")
        self.assertNotIn("model_year", x["hints"])  # never invented
        self.assertIn("https://example.org/page", c)

    def test_04_scope_fail_closed(self):
        self.assertEqual(core.scope_label("PUBLIC_ONLY"), "PUBLIC")
        for s in ("LOCAL_ONLY", None, "", "public"):
            self.assertEqual(core.scope_label(s) if s != "public" else core.scope_label("PUBLIC"), "LOCAL_ONLY")

    # ---- classification
    def test_05_classify_direct_original(self):
        self.assertEqual(core.classify_url("https://upload.wikimedia.org/wikipedia/commons/a/ab/X.jpg"), "DIRECT_ORIGINAL")

    def test_06_classify_thumbnail(self):
        self.assertEqual(core.classify_url("https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/X.jpg/320px-X.jpg"),
                         "THUMBNAIL")

    def test_07_classify_resized_derivative(self):
        for u in ("https://cdn.example.com/2024/11/a-768x512.jpg", "https://media.example.com/u/abc-l.jpg.webp",
                  "https://d.example.com/image/upload/f_auto,q_auto/x.jpg"):
            self.assertEqual(core.classify_url(u), "RESIZED_DERIVATIVE", u)

    def test_08_classify_gallery_page_and_cgi(self):
        self.assertEqual(core.classify_url("https://press.example.com/model.html"), "GALLERY_PAGE")
        self.assertEqual(core.classify_url("https://wizz.x.com/images/exterior/studioProportional/left/t_123"), "CGI")

    def test_09_commons_page_resolves_by_md5_scheme(self):
        u = core.commons_original_url("https://commons.wikimedia.org/wiki/File:Example.jpg")
        self.assertEqual(u, "https://upload.wikimedia.org/wikipedia/commons/a/a9/Example.jpg")

    def test_10_plan_merges_duplicate_urls_and_marks_scope(self):
        d = self.tmp
        body = '```json\n{"a":{"url":"https://upload.wikimedia.org/wikipedia/commons/a/a9/Example.jpg"}}\n```'
        (d / "1.md").write_bytes(payload(body))
        (d / "2.md").write_bytes(payload("https://commons.wikimedia.org/wiki/File:Example.jpg"))
        subs = [{"issue": 1, "label": "LOCAL_ONLY", "sha256_verified": True},
                {"issue": 2, "label": "PUBLIC", "sha256_verified": True},
                {"issue": 3, "label": "PUBLIC", "sha256_verified": False}]
        plan = build_plan(subs, d)
        from scripts.darkroom.run_darkroom import sanitize
        man = {"assets": [{**plan[0], "scope": "PUBLIC", "status": "DOWNLOADED"}]}
        st = {k: 0 for k in ("candidate_targets", "attempted", "downloaded", "quarantined", "restricted", "broken",
                             "exact_duplicate_files", "near_duplicate_pairs", "unique_photos", "pilot_filled")}
        out = json.dumps(sanitize(man, st, subs))
        self.assertNotIn("upload.wikimedia.org/wikipedia/commons/a/a9", out)  # LOCAL_ONLY-first URL not exported
        held = {"assets": [{**plan[0], "scope": "PUBLIC", "status": "HELD_POLICY_WITHDRAWN"}]}
        res = sanitize(held, st, subs)
        self.assertEqual(res["public_assets"], [])
        self.assertEqual(res["public_held_policy_withdrawn"], 1)
        self.assertEqual(len(plan), 1)
        self.assertEqual(plan[0]["scope"], "PUBLIC")
        self.assertEqual(plan[0]["submissions"], [1, 2])
        # the LOCAL_ONLY URL variant is not recorded as public provenance
        self.assertEqual(plan[0]["public_urls"], ["https://commons.wikimedia.org/wiki/File:Example.jpg"])

    # ---- validation
    def test_11_magic_bytes(self):
        self.assertEqual(core.sniff(jpeg()), "image/jpeg")
        self.assertEqual(core.sniff(png()), "image/png")
        self.assertEqual(core.sniff(b"RIFF\0\0\0\0WEBPVP8 "), "image/webp")
        self.assertTrue(core.validate_image(jpeg()).ok)

    def test_12_html_posing_as_image_rejected(self):
        v = core.validate_image(b"<!DOCTYPE html><html>login</html>", "image/jpeg")
        self.assertFalse(v.ok)
        self.assertEqual(v.reason, "HTML_NOT_IMAGE")
        self.assertFalse(core.validate_image(jpeg(), "text/html").ok)
        self.assertEqual(core.validate_image(jpeg(), "image/png").reason, "MIME_MISMATCH:image/png")

    def test_13_truncated_or_corrupt_rejected(self):
        data = jpeg(400, 300)
        self.assertFalse(core.validate_image(data[: len(data) // 2]).ok)
        self.assertTrue(core.validate_image(data + b"SEFH\x00\x00SEFT").ok)  # vendor trailer after EOI is legal
        p = bytearray(png(400, 300))
        p[60:80] = b"\xff" * 20  # corrupt IDAT stream / CRC
        self.assertFalse(core.validate_image(bytes(p)).ok)
        self.assertFalse(core.validate_image(b"\xff\xd8\xff" + b"\x00" * 50 + b"\xff\xd9").ok)

    def test_14_size_cap(self):
        self.assertEqual(core.validate_image(jpeg(), max_bytes=10).reason, "SIZE_CAP_EXCEEDED")

    def test_15_safe_path_containment(self):
        with self.assertRaises(ValueError):
            core.safe_join(self.tmp, "..", "evil.jpg")
        self.assertTrue(str(core.safe_join(self.tmp, "a.jpg")).startswith(str(self.tmp.resolve())))

    def test_16_deterministic_filenames(self):
        aid = core.asset_id_for("https://x.org/a%20b.jpg")
        self.assertEqual(aid, core.asset_id_for("https://X.ORG/a b.jpg"))
        n = core.original_filename(aid, "ab" * 32, "image/jpeg")
        self.assertRegex(n, r"^DR-[0-9A-F]{12}__[0-9a-f]{16}\.jpg$")
        with self.assertRaises(ValueError):
            core.original_filename("../x", "ab" * 32, "image/jpeg")

    # ---- downloader against 127.0.0.1
    def test_17_download_keeps_original_bytes_and_sha(self):
        data = jpeg(300, 200)
        ROUTES["/a.jpg"] = (200, {"Content-Type": "image/jpeg"}, data)
        r = self.dl().fetch("DR-000000000001", self.base + "/a.jpg")
        self.assertEqual(r["status"], "DOWNLOADED")
        self.assertEqual(Path(r["local_path"]).read_bytes(), data)
        self.assertEqual(r["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual((r["width"], r["height"]), (300, 200))

    def test_18_retry_on_5xx_then_success(self):
        data = jpeg()
        ROUTES["/f.jpg"] = lambda n: (500, {}, b"") if n < 3 else (200, {"Content-Type": "image/jpeg"}, data)
        r = self.dl().fetch("DR-000000000002", self.base + "/f.jpg")
        self.assertEqual((r["status"], r["attempts"]), ("DOWNLOADED", 3))

    def test_19_429_retry_after_honoured(self):
        data = jpeg()
        ROUTES["/r.jpg"] = lambda n: (429, {"Retry-After": "7"}, b"") if n == 1 else (200, {"Content-Type": "image/jpeg"}, data)
        r = self.dl().fetch("DR-000000000003", self.base + "/r.jpg")
        self.assertEqual(r["status"], "DOWNLOADED")
        self.assertIn(7.0, self.sleeps)
        ROUTES["/long.jpg"] = (429, {"Retry-After": "3600"}, b"")
        r2 = self.dl().fetch("DR-000000000013", self.base + "/long.jpg")
        self.assertEqual(r2["status"], "DEFERRED")
        self.assertFalse(r2["final"])

    def test_20_404_is_broken_without_retry_and_max_3_retries(self):
        r = self.dl().fetch("DR-000000000004", self.base + "/missing.jpg")
        self.assertEqual((r["status"], r["attempts"]), ("BROKEN", 1))
        ROUTES["/down.jpg"] = (503, {}, b"")
        r = self.dl().fetch("DR-000000000014", self.base + "/down.jpg")
        self.assertEqual(r["attempts"], 4)  # 1 + 3 retries

    def test_21_403_is_restricted_not_bypassed(self):
        ROUTES["/p.jpg"] = (403, {}, b"forbidden")
        r = self.dl().fetch("DR-000000000005", self.base + "/p.jpg")
        self.assertEqual(r["status"], "RESTRICTED")
        self.assertEqual(HITS["/p.jpg"], 1)

    def test_22_robots_disallow_is_restricted_and_not_fetched(self):
        ROUTES["/private/x.jpg"] = (200, {"Content-Type": "image/jpeg"}, jpeg())
        r = self.dl().fetch("DR-000000000006", self.base + "/private/x.jpg")
        self.assertEqual(r["status"], "RESTRICTED")
        self.assertNotIn("/private/x.jpg", HITS)
        ROUTES["/robots.txt"] = (403, {}, b"")
        r = self.dl().fetch("DR-000000000016", self.base + "/ok.jpg")
        self.assertEqual(r["status"], "RESTRICTED")
        ROUTES["/robots.txt"] = (503, {}, b"")
        r = self.dl().fetch("DR-000000000017", self.base + "/ok.jpg")
        self.assertEqual(r["status"], "RESTRICTED")
        ROUTES["/robots.txt"] = (200, {}, b"User-agent: *\nDisallow: /private/\n")
        ROUTES["/redir.jpg"] = (302, {"Location": "/private/y.jpg"}, b"")
        r = self.dl().fetch("DR-000000000018", self.base + "/redir.jpg")
        self.assertEqual(r["status"], "RESTRICTED")  # redirect hop is robots-checked
        self.assertNotIn("/private/y.jpg", HITS)
        ROUTES["/x.jpg"] = (302, {"Location": "http://localhost:1/other.jpg"}, b"")
        r = self.dl().fetch("DR-000000000019", self.base + "/x.jpg")
        self.assertEqual(r["status"], "RESTRICTED")  # cross-host redirect refused
        r = self.dl().fetch("DR-000000000020", self.base + "/account/login.jpg")
        self.assertEqual(r["status"], "RESTRICTED")

    def test_23_checkpoint_resume_skips_completed(self):
        ROUTES["/c.jpg"] = (200, {"Content-Type": "image/jpeg"}, jpeg())
        self.dl().fetch("DR-000000000007", self.base + "/c.jpg")
        self.dl().fetch("DR-000000000007", self.base + "/c.jpg")  # new process, same checkpoint
        self.assertEqual(HITS["/c.jpg"], 1)

    def test_24_bounded_concurrency_and_html_quarantine(self):
        with self.assertRaises(ValueError):
            self.dl(max_workers=5)
        ROUTES["/h.jpg"] = (200, {"Content-Type": "image/jpeg"}, b"<html><body>captcha</body></html>")
        items = [(f"DR-0000000001{i:02d}", self.base + ("/h.jpg" if i == 0 else f"/n{i}.jpg")) for i in range(8)]
        d = self.dl(max_workers=4)
        res = d.run(items)
        self.assertLessEqual(d.peak_active, 4)
        self.assertEqual(res[0]["status"], "QUARANTINED")
        self.assertFalse(list((self.tmp / "o").glob("*")))

    # ---- duplicates
    def test_25_exact_duplicate_by_sha(self):
        a = jpeg()
        self.assertEqual(core.sha256_bytes(a), core.sha256_bytes(bytes(a)))
        self.assertNotEqual(core.sha256_bytes(a), core.sha256_bytes(jpeg(color=(0, 0, 255))))

    def test_26_near_duplicate_by_dhash(self):
        big = jpeg(400, 300, (230, 230, 230), (100, 120, 300, 220))
        small = jpeg(200, 150, (230, 230, 230), (50, 60, 150, 110))
        other = jpeg(400, 300, (230, 230, 230), (10, 10, 60, 290))
        self.assertLessEqual(core.hamming(core.dhash(big), core.dhash(small)), 6)
        self.assertGreater(core.hamming(core.dhash(big), core.dhash(other)), 6)

    def test_26b_background_and_straightness(self):
        white = Image.new("RGB", (300, 200), (250, 250, 250))
        ImageDraw.Draw(white).rectangle((60, 60, 240, 160), fill=(20, 20, 120))
        b = io.BytesIO(); white.save(b, "PNG")
        self.assertEqual(core.background_type(b.getvalue()), "WHITE_STUDIO")
        t = Image.new("RGBA", (300, 200), (0, 0, 0, 0))
        ImageDraw.Draw(t).rectangle((60, 60, 240, 160), fill=(200, 0, 0, 255))
        b = io.BytesIO(); t.save(b, "PNG")
        self.assertEqual(core.background_type(b.getvalue()), "TRANSPARENT")
        grey = Image.new("RGB", (300, 200), (200, 200, 200))
        b = io.BytesIO(); grey.save(b, "PNG")
        self.assertEqual(core.background_type(b.getvalue()), "PLAIN_GREY")
        env = Image.linear_gradient("L").resize((300, 200)).convert("RGB")
        b = io.BytesIO(); env.save(b, "PNG")
        self.assertEqual(core.background_type(b.getvalue()), "ENVIRONMENT")
        self.assertEqual(core.background_type(b"<html>"), "UNKNOWN")
        self.assertEqual(core.view_straightness("LEFT"), "ORTHOGONAL")
        self.assertEqual(core.view_straightness("FRONT_LEFT"), "THREE_QUARTER")
        self.assertEqual(core.view_straightness(None), "UNKNOWN")
        self.assertTrue(core.background_removal_terms("CC BY-SA 4.0", "x").startswith("APPEARS_PERMITTED"))
        self.assertEqual(core.background_removal_terms("CC BY-ND 4.0", "x"), "NOT_PERMITTED_BY_CLAIMED_TERMS")
        self.assertEqual(core.background_removal_terms("CC BY-NC-ND 4.0", "x"), "NOT_PERMITTED_BY_CLAIMED_TERMS")
        self.assertEqual(core.background_removal_terms(None, "x"), "UNKNOWN")

    def test_26c_targets_and_discovery(self):
        from scripts.darkroom import targets as tg
        T = tg.build_targets(REPO)
        self.assertGreater(len(T), 100)
        keys = {(t["manufacturer"].lower(), t["model"].lower(), t["generation"]) for t in T}
        self.assertEqual(len(keys), len(T))  # deduplicated
        self.assertEqual(T[[t["model"] for t in T].index("EV3")]["manufacturer"], "Kia")
        tid = tg.match_target("Kia_EV3_Earth_front.jpg", T)
        self.assertEqual(next(t["model"] for t in T if t["target_id"] == tid), "EV3")
        self.assertIsNotNone(tg.match_target("MG4_EV_Automesse.jpg", T))
        self.assertIsNone(tg.match_target("Random_Landscape.jpg", T))
        body = ('<meta property="og:image" content="/img/a.jpg"><a href="https://commons.wikimedia.org/wiki/File:Example.jpg">x</a>'
                '<img src="https://upload.wikimedia.org/wikipedia/commons/thumb/a/a9/Example.jpg/120px-Example.jpg">'
                '<a href="/page.html">p</a><a href="javascript:alert(1)">j</a>')
        links = {l["url"]: l["kind"] for l in tg.extract_image_links("https://press.example.com/x/", body)}
        self.assertIn("https://press.example.com/img/a.jpg", links)
        self.assertEqual(links["https://upload.wikimedia.org/wikipedia/commons/a/a9/Example.jpg"], "commons-file-link")
        self.assertEqual(len(links), 2)  # thumbnail, page link and javascript: dropped

    # ---- identity
    def test_27_pilot_identity_never_substitutes(self):
        self.assertEqual(core.pilot_match("Kia_EV3_Air_front.jpg")[0], "KIA_EV3_AIR")
        for t in ("Kia_EV3_GT-Line.jpg", "Kia_EV3_Earth.jpg", "Kia EV3 GT.jpg"):
            self.assertIsNone(core.pilot_match(t)[0], t)
        self.assertIn("FAMILY_ONLY", core.pilot_match("Kia_EV3.jpg")[1])
        self.assertIsNone(core.pilot_match("Skoda Elroq RS")[0])
        self.assertIsNone(core.pilot_match("VW Golf VIII GTI")[0])
        self.assertIsNone(core.pilot_match("VW_Golf_1.5_TSI_GOAL_(VIII,_Facelift)")[0])
        self.assertIsNone(core.pilot_match("Tesla Model Y Performance")[0])
        self.assertEqual(core.normalize_view("2024 Car, front left.jpg"), "FRONT_LEFT")
        self.assertIsNone(core.normalize_view("Car_DSC_1234.jpg"))

    # ---- calibration (synthetic only)
    def test_28_calibration_contract(self):
        long_car = cal.Dimensions(4800, 1900, 1600, "excluding_mirrors")
        short_car = cal.Dimensions(4000, 1800, 1500, "excluding_mirrors")
        s = cal.common_px_per_mm([long_car, short_car], "LEFT", 2200, 1400)
        with self.assertRaisesRegex(cal.CalibrationError, "MIRROR_CONVENTION_MISMATCH"):
            cal.common_px_per_mm([long_car, cal.Dimensions(4000, 2000, 1500, "including_mirrors")], "FRONT", 2200, 1400,
                                 "excluding_mirrors")
        with self.assertRaisesRegex(cal.CalibrationError, "NON_POSITIVE"):
            cal.Dimensions(0, 1, 1)
        self.assertAlmostEqual(s, min(2200 / 4800, 1400 / 1600))
        # synthetic side photo: car 2400x800 px in a 3000x1100 image => 2 mm/px; height 1600 mm => 800 px
        b = cal.Bounds(100, 100, 2500, 900)
        c = cal.calibrate("LEFT", long_car, b, 3000, 1100, s)
        self.assertAlmostEqual(b.w * c["factor"], 4800 * s)
        self.assertAlmostEqual(c["secondary_relative_error"], 0.0, places=6)
        img = Image.new("RGB", (3000, 1100), "white")
        out, info = cal.place_on_canvas(img, c, b)
        w, h = info["scaled_size"]
        self.assertAlmostEqual(w / h, 3000 / 1100, places=2)  # uniform scaling only
        cf = cal.calibrate("FRONT", long_car, cal.Bounds(0, 0, 1900, 1600), 2000, 2000, s, mirror_convention="excluding_mirrors")
        self.assertEqual(cf["axis"], "width")
        for kw, err in (({"view": "FRONT_LEFT"}, "DISPLAY_ONLY"), ({"view": "LEFT", "mirrored": True}, "MIRRORED"),
                        ({"view": "FRONT"}, "MIRROR_CONVENTION_REQUIRED")):
            view = kw.pop("view")
            with self.assertRaisesRegex(cal.CalibrationError, err):
                cal.calibrate(view, long_car, b, 3000, 1100, s, **kw)
        with self.assertRaisesRegex(cal.CalibrationError, "SECONDARY_TOLERANCE"):
            cal.calibrate("LEFT", long_car, cal.Bounds(100, 100, 2500, 950), 3000, 1100, s)
        with self.assertRaisesRegex(cal.CalibrationError, "INVALID_BOUNDS"):
            cal.calibrate("LEFT", long_car, cal.Bounds(0, 0, 4000, 10), 3000, 1100, s)
        with self.assertRaisesRegex(cal.CalibrationError, "MISSING_DIMENSION"):
            cal.calibrate("LEFT", cal.Dimensions(None, 1, 1), b, 3000, 1100, s)
        f = cal.fit_uniform(1000, 500, 2400, 1600)
        self.assertTrue(f["limited_resolution"])
        self.assertEqual(f["scale"], 1.0)
        with self.assertRaisesRegex(cal.CalibrationError, "UPSCALE_REQUIRED"):
            cal.calibrate("LEFT", long_car, cal.Bounds(0, 0, 100, 33), 100, 40, s)
        raw = jpeg(600, 300)
        sha = hashlib.sha256(raw).hexdigest()
        with self.assertRaises(PermissionError):
            cal.normalize_image(raw, decisions={})
        with self.assertRaises(PermissionError):  # approval bound to other bytes does not transfer
            cal.normalize_image(jpeg(600, 301), decisions={sha: {"decision": "APPROVE", "sha256": sha}})
        ok, _ = cal.normalize_image(raw, decisions={sha: {"decision": "APPROVE", "sha256": sha}})
        self.assertEqual(ok.size, cal.MASTER)
        self.assertEqual(cal.composite_white(ok).getpixel((0, 0)), (255, 255, 255))

    # ---- gallery
    def test_29_gallery_offline_no_preapproval(self):
        asset = {"asset_id": "DR-000000000001", "sha256": "a" * 64, "local_href": "01_Originals/x.jpg",
                 "manufacturer": None, "model": None, "generation": None, "trim": None, "view": None, "width": 10,
                 "height": 10, "bytes": 1, "mime": "image/jpeg", "classification": "DIRECT_ORIGINAL", "scope": "LOCAL_ONLY",
                 "submissions": [1], "source_url": "https://x</script><script>alert(1)"}
        h = gallery.build_gallery([asset], {"Kia EV3 Air": ["FRONT"]}, 0, 40)
        self.assertNotRegex(h, r"<script[^>]+src=|<link[^>]+href=|cdn\.|https?://[^\"']*\.js")
        self.assertEqual(h.count("</script>"), 2)  # injected text cannot close the data block
        for x in gallery.DECISIONS:
            self.assertIn(x, h)
        self.assertIn("HASH_MISMATCH", h)
        self.assertIn("asset_id+':'+a.sha256", h)
        with self.assertRaises(ValueError):
            gallery.build_gallery([dict(asset, decision="APPROVE")], {}, 0, 40)

    # ---- git hygiene
    def test_30_no_image_binaries_tracked_and_workspace_ignored(self):
        files = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True).stdout.split("\n")
        bad = [f for f in files if re.search(r"\.(jpe?g|png|webp|gif|tiff?|avif|heic|bmp)$", f, re.I)]
        self.assertEqual(bad, [])
        for probe in ("CarAutopsy-OPTICS/01_Originals/a.jpg", "scripts/darkroom/x.webp", "data/optics/originals/b.png"):
            r = subprocess.run(["git", "check-ignore", "-q", "--no-index", probe], cwd=REPO)
            self.assertEqual(r.returncode, 0, probe)


if __name__ == "__main__":
    unittest.main()
