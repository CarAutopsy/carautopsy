"""Polite, resumable image downloader for OPERATION DARKROOM (stdlib only).

- bounded concurrency (<=4) with a per-host lock and minimum delay
- robots.txt fetched with our own User-Agent; 401/403 on robots => RESTRICTED (fail closed)
- timeouts, up to 3 retries with exponential backoff, 429/503 Retry-After honoured
- 401/403/451 or login/paywall redirects => RESTRICTED, never bypassed
- streaming size cap, validation before acceptance, originals written byte-exact
- checkpoint manifest (JSON) written after every item for resume
"""
from __future__ import annotations

import datetime
import email.utils
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from . import core

USER_AGENT = "CarAutopsyDarkroom/0.1 (private internal research prototype; no redistribution)"
MAX_WORKERS = 4
LOGIN_HINTS = ("login", "signin", "sign-in", "account", "paywall", "captcha", "challenge")


class Checkpoint:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.data: dict[str, dict] = {}
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                self.path.replace(self.path.with_suffix(f".corrupt-{int(time.time())}"))
                self.data = {}  # items are refetchable; one writer per checkpoint is assumed

    def done(self, key: str) -> bool:
        return self.data.get(key, {}).get("final", False)

    def put(self, key: str, rec: dict) -> None:
        with self.lock:
            self.data[key] = rec
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=1, sort_keys=True), encoding="utf-8")
            for i in range(10):  # Windows: a reader or scanner may briefly hold the target open
                try:
                    tmp.replace(self.path)
                    break
                except PermissionError:
                    if i == 9:
                        raise
                    time.sleep(0.2 * (i + 1))


def _retry_after(value: str | None, default: float) -> float:
    if not value:
        return default
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(value)
        if dt is None:
            return default
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return max(0.0, dt.timestamp() - time.time())
    except (TypeError, ValueError, IndexError):
        return default


class Downloader:
    def __init__(self, originals: Path, quarantine: Path, checkpoint: Path, *, host_delay: float = 1.0,
                 timeout: float = 30.0, retries: int = 3, backoff: float = 2.0, max_bytes: int = core.MAX_BYTES_DEFAULT,
                 max_workers: int = MAX_WORKERS, sleep: Callable[[float], None] = time.sleep,
                 max_retry_after: float = 120.0):
        if not 1 <= max_workers <= MAX_WORKERS:
            raise ValueError("concurrency must be 1..4")
        if not 0 <= retries <= 3:
            raise ValueError("retries must be 0..3")
        if host_delay < 0:
            raise ValueError("host_delay must be >= 0")
        self.originals, self.quarantine = Path(originals), Path(quarantine)
        self.originals.mkdir(parents=True, exist_ok=True)
        self.quarantine.mkdir(parents=True, exist_ok=True)
        self.cp = Checkpoint(checkpoint)
        self.host_delay, self.timeout, self.retries, self.backoff = host_delay, timeout, retries, backoff
        self.max_bytes, self.max_workers = max_bytes, max_workers
        self.sleep, self.max_retry_after = sleep, max_retry_after
        self._host_locks: dict[str, threading.Lock] = {}
        self._host_last: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | str] = {}
        self._meta = threading.Lock()
        self._crawl_delay: dict[str, float] = {}
        self._opener = urllib.request.build_opener(_CheckedRedirect(self))
        self._host_block: dict[str, float] = {}
        self.active = 0
        self.peak_active = 0

    # -- politeness
    def _host_lock(self, host: str) -> threading.Lock:
        with self._meta:
            return self._host_locks.setdefault(host, threading.Lock())

    def _wait_host(self, host: str) -> None:
        last = self._host_last.get(host)
        if last is not None:
            gap = max(self.host_delay, self._crawl_delay.get(host, 0.0)) - (time.monotonic() - last)
            if gap > 0:
                self.sleep(gap)
        self._host_last[host] = time.monotonic()

    def robots_allows(self, url: str) -> tuple[bool, str]:
        p = urllib.parse.urlsplit(url)
        base = f"{p.scheme}://{p.netloc.lower()}"
        if base not in self._robots:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    if "html" in (r.headers.get("Content-Type") or "").lower():
                        return False, "robots.txt answered with HTML (treated as unavailable)"
                    rp = urllib.robotparser.RobotFileParser()
                    rp.parse(r.read(512 * 1024).decode("utf-8", "replace").splitlines())
                    self._robots[base] = rp
            except urllib.error.HTTPError as e:
                e.close()
                if e.code in (401, 403, 451):
                    self._robots[base] = "DENY"
                elif 400 <= e.code < 500 and e.code != 429:
                    self._robots[base] = "ALLOW"  # RFC 9309: 4xx => no restrictions
                else:  # 429/5xx => unavailable => disallow now, not cached
                    return False, f"robots.txt unavailable (HTTP {e.code})"
            except Exception:  # noqa: BLE001
                return False, "robots.txt unreachable"
        rp = self._robots[base]
        if rp == "DENY":
            return False, "robots.txt access denied (401/403) - treated as access control"
        if rp == "ALLOW":
            return True, "robots.txt absent"
        cd = rp.crawl_delay(USER_AGENT)
        if cd:
            self._crawl_delay[p.netloc] = float(cd)
        return (rp.can_fetch(USER_AGENT, url), "robots.txt rule")

    # -- one URL
    def fetch(self, key: str, url: str) -> dict:
        if self.cp.done(key):
            prev = self.cp.data[key]
            lp = prev.get("local_path")
            if prev.get("status") != "DOWNLOADED" or (
                    lp and Path(lp).is_file() and core.sha256_bytes(Path(lp).read_bytes()) == prev.get("sha256")):
                return prev
            # original missing or altered since the last run: fetch again
        prev = self.cp.data.get(key, {})
        if prev.get("status") == "DEFERRED" and prev.get("not_before", 0) > time.time():
            return prev
        with self._meta:
            self.active += 1
            self.peak_active = max(self.peak_active, self.active)
        try:
            rec = self._fetch(key, url)
        finally:
            with self._meta:
                self.active -= 1
        rec["final"] = rec["status"] != "DEFERRED"  # deferred items are retried on the next resume
        self.cp.put(key, rec)
        return rec

    def _fetch(self, key: str, url: str) -> dict:
        rec: dict = {"key": key, "url": url, "attempts": 0, "retrieved_utc": None}
        if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
            rec.update(status="BROKEN", reason="UNSUPPORTED_SCHEME")
            return rec
        if any(h in url.lower() for h in LOGIN_HINTS):
            rec.update(status="RESTRICTED", reason="URL looks access-controlled (login/paywall)")
            return rec
        host = urllib.parse.urlsplit(url).netloc.lower()
        with self._host_lock(host):
            blocked = self._host_block.get(host, 0)
            if blocked > time.time():
                rec.update(status="DEFERRED", reason="host rate-limited (earlier Retry-After)", not_before=blocked)
                return rec
            ok, why = self.robots_allows(url)
            if not ok:
                rec.update(status="RESTRICTED", reason=why)
                return rec
            for attempt in range(self.retries + 1):
                rec["attempts"] = attempt + 1
                self._wait_host(host)
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "image/*"})
                    with self._opener.open(req, timeout=self.timeout) as r:
                        rec["final_url"] = r.geturl()
                        clen = r.headers.get("Content-Length")
                        if clen and clen.isdigit() and int(clen) > self.max_bytes:
                            rec.update(status="BROKEN", reason="SIZE_CAP_EXCEEDED")
                            return rec
                        data = r.read(self.max_bytes + 1)
                        ctype = r.headers.get("Content-Type")
                        rec["http_status"] = r.status
                        if clen and clen.isdigit() and len(data) < int(clen):
                            raise _Retryable("short read")
                except _Restricted as e:
                    rec.update(status="RESTRICTED", reason=str(e))
                    return rec
                except urllib.error.HTTPError as e:
                    rec["http_status"] = e.code
                    e.close()
                    if e.code in (401, 403, 407, 451):
                        rec.update(status="RESTRICTED", reason=f"HTTP {e.code}")
                        return rec
                    if e.code in (429, 503):
                        wait = _retry_after(e.headers.get("Retry-After"), self.backoff * 2 ** attempt)
                        if wait > self.max_retry_after or attempt >= self.retries:
                            rec.update(status="DEFERRED", reason=f"HTTP {e.code} Retry-After {wait:.0f}s",
                                       not_before=time.time() + wait)
                            self._host_block[host] = time.time() + wait
                            return rec
                        rec.setdefault("waits", []).append(round(wait, 3))
                        self.sleep(wait)
                        continue
                    if 500 <= e.code < 600 and attempt < self.retries:
                        self.sleep(self.backoff * 2 ** attempt)
                        continue
                    rec.update(status="BROKEN", reason=f"HTTP {e.code}")
                    return rec
                except (_Retryable, urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                    if attempt < self.retries:
                        self.sleep(self.backoff * 2 ** attempt)
                        continue
                    rec.update(status="BROKEN", reason=f"NETWORK:{type(e).__name__}")
                    return rec
                rec["retrieved_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                return self._accept(rec, data, ctype)
        rec.update(status="BROKEN", reason="RETRIES_EXHAUSTED")
        return rec

    def _accept(self, rec: dict, data: bytes, ctype: str | None) -> dict:
        sha = core.sha256_bytes(data)
        v = core.validate_image(data, ctype, self.max_bytes)
        rec.update(sha256=sha, bytes=len(data), content_type=ctype)
        if not v.ok:
            qpath = core.safe_join(self.quarantine, f"{rec['key']}__{sha[:16]}.quarantine")
            qpath.write_bytes(data)
            rec.update(status="QUARANTINED", reason=v.reason, local_path=str(qpath))
            return rec
        name = core.original_filename(rec["key"], sha, v.mime)
        path = core.safe_join(self.originals, name)
        if not path.exists():
            tmp = path.with_suffix(path.suffix + ".part")
            tmp.write_bytes(data)
            tmp.replace(path)
        rec.update(status="DOWNLOADED", mime=v.mime, width=v.width, height=v.height, local_path=str(path),
                   decoder=v.decoder)
        return rec

    def run(self, items: list[tuple[str, str]]) -> list[dict]:
        with ThreadPoolExecutor(max_workers=self.max_workers) as ex:
            return list(ex.map(lambda kv: self._safe(*kv), items))

    def _safe(self, key: str, url: str) -> dict:
        try:
            return self.fetch(key, url)
        except Exception as e:  # noqa: BLE001 - recover from individual failures
            rec = {"key": key, "url": url, "status": "BROKEN", "reason": f"INTERNAL:{type(e).__name__}:{e}",
                   "final": True}
            self.cp.put(key, rec)
            return rec


class _Retryable(Exception):
    pass


class _Restricted(Exception):
    pass


class _CheckedRedirect(urllib.request.HTTPRedirectHandler):
    """Each redirect hop must be http(s), not a login/paywall URL, and allowed by that host's robots.txt."""

    max_redirections = 5

    def __init__(self, dl):
        self.dl = dl

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        p = urllib.parse.urlsplit(newurl)
        reason = None
        if p.scheme not in ("http", "https"):
            reason = f"redirect to non-http scheme {p.scheme}"
        elif p.netloc.lower() != urllib.parse.urlsplit(req.full_url).netloc.lower():
            reason = "cross-host redirect refused (host allowlist and per-host pacing apply to the original host)"
        elif any(h in newurl.lower() for h in LOGIN_HINTS):
            reason = "redirected to access-controlled page"
        else:
            ok, why = self.dl.robots_allows(newurl)
            if not ok:
                reason = f"redirect target disallowed: {why}"
        if reason:
            try:
                fp.read()
                fp.close()
            except Exception:  # noqa: BLE001
                pass
            raise _Restricted(reason)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_html(dl: "Downloader", url: str, max_bytes: int = 5 * 1024 * 1024) -> tuple[str, str | None, str]:
    """Polite single-page fetch for one-hop link discovery. Returns (status, body, reason)."""
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        return "BROKEN", None, "UNSUPPORTED_SCHEME"
    if any(h in url.lower() for h in LOGIN_HINTS):
        return "RESTRICTED", None, "URL looks access-controlled (login/paywall)"
    host = urllib.parse.urlsplit(url).netloc.lower()
    with dl._host_lock(host):
        if dl._host_block.get(host, 0) > time.time():
            return "DEFERRED", None, "host rate-limited"
        ok, why = dl.robots_allows(url)
        if not ok:
            return "RESTRICTED", None, why
        dl._wait_host(host)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
        try:
            with dl._opener.open(req, timeout=dl.timeout) as r:
                ctype = (r.headers.get("Content-Type") or "").lower()
                if "html" not in ctype:
                    return "SKIPPED", None, f"not html ({ctype or 'no content-type'})"
                return "OK", r.read(max_bytes).decode("utf-8", "replace"), ""
        except _Restricted as e:
            return "RESTRICTED", None, str(e)
        except urllib.error.HTTPError as e:
            e.close()
            if e.code in (429, 503):
                dl._host_block[host] = time.time() + _retry_after(e.headers.get("Retry-After"), 60.0)
                return "DEFERRED", None, f"HTTP {e.code}"
            return ("RESTRICTED" if e.code in (401, 403, 407, 451) else "BROKEN"), None, f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            return "BROKEN", None, f"NETWORK:{type(e).__name__}"
