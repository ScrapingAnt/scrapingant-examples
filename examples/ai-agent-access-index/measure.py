#!/usr/bin/env python3
"""Measure AI-agent access signals for a list of sites.

Usage:
  python measure.py --sites industries/ecommerce/sites.csv --out results/ecommerce
  python measure.py --sites ... --out ... --no-browser    # skip headless Chrome step

Per site it makes at most these requests, one at a time:
  1. GET /robots.txt                       (declared research user agent)
  2. GET /  with a Chrome user agent       (plain HTTP client, no JavaScript)
  3. GET /  with the declared research user agent
  4. GET /llms.txt                          (declared research user agent)
  5. GET /sitemap.xml only if robots.txt lists no sitemap
  6. GET developer.<domain> and developers.<domain> (hint for a public developer portal)
  7. one headless Chrome page load of /     (unless --no-browser)
Response bodies are not stored; only robots.txt text and derived fields are.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import datetime as dt
import json
import os
import platform
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_access import robots as rb  # noqa: E402
from ai_access.bots import AI_BOTS, CONTROL_BOTS, LEGACY_TOKENS  # noqa: E402
from ai_access.fingerprints import classify_response, detect_vendors  # noqa: E402
from ai_access.html_text import extract  # noqa: E402

RESEARCH_UA = "Mozilla/5.0 (compatible; ScrapingAntResearch/1.0; +https://github.com/ScrapingAnt/scrapingant-examples/tree/main/examples/ai-agent-access-index)"
CHROME_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
CHROME_HEADERS = {
    "User-Agent": CHROME_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
    "Upgrade-Insecure-Requests": "1",
}
TIMEOUT = 20
SCHEME = os.environ.get("AI_ACCESS_SCHEME", "https")  # "http" only for the local smoke test
KEEP_HEADERS = {"server", "via", "cf-ray", "cf-mitigated", "x-cache", "x-served-by", "akamai-grn", "x-iinfo", "x-cdn",
                "x-datadome", "x-amz-cf-id", "x-vercel-id", "x-vercel-mitigated", "content-type", "x-robots-tag",
                "x-amzn-waf-action", "x-kpsdk-ct", "x-azure-ref", "location"}


def fetch(url: str, headers: dict, max_bytes: int = 3_000_000) -> dict:
    t0 = time.time()
    try:
        r = requests.get(url, headers=headers, timeout=TIMEOUT, allow_redirects=True, stream=True)
        body = r.raw.read(max_bytes, decode_content=True) if r.raw else b""
        enc = r.encoding or "utf-8"
        text = body.decode(enc, errors="replace")
        cookies = sorted({c.name for resp in (r.history + [r]) for c in resp.cookies})
        set_cookie = " ".join(resp.headers.get("set-cookie", "") for resp in (r.history + [r]))
        cookies += sorted(set(re.findall(r"(?:^|[,;]\s*)([A-Za-z0-9_\-]+)=", set_cookie)) - set(cookies))
        r.close()
        return {"status": r.status_code, "url": r.url, "headers": dict(r.headers), "cookies": cookies,
                "text": text, "elapsed": round(time.time() - t0, 2), "error": None}
    except requests.RequestException as e:
        return {"status": None, "url": url, "headers": {}, "cookies": [], "text": "",
                "elapsed": round(time.time() - t0, 2), "error": type(e).__name__}


def page_summary(resp: dict) -> dict:
    meta = extract(resp["text"]) if resp["text"] else {"title": "", "words": 0, "jsonld_types": [], "has_og": False, "hydration_data": False}
    vendors = detect_vendors(resp["headers"], resp["cookies"], resp["text"])
    outcome = classify_response(resp["status"], resp["text"], meta["words"], resp["error"])
    return {
        "status": resp["status"], "final_url": resp["url"], "outcome": outcome, "error": resp["error"],
        "elapsed": resp["elapsed"], "words": meta["words"], "title": meta["title"],
        "jsonld_types": meta["jsonld_types"], "has_og": meta["has_og"], "hydration_data": meta["hydration_data"],
        "vendors_edge": vendors["edge"], "vendors_bot": vendors["bot"], "vendor_evidence": vendors["evidence"],
        "headers": {k.lower(): v for k, v in resp["headers"].items() if k.lower() in KEEP_HEADERS},
        "cookie_names": resp["cookies"][:40],
    }


def registrable(host: str) -> str:
    host = host.lower().removeprefix("www.")
    return host


def _robots_body(r: dict) -> str | None:
    """robots.txt text if this response is a usable robots file, '' if the site has none, None if we were refused."""
    if r["status"] == 200 and "<html" not in r["text"][:500].lower() and "<!doctype" not in r["text"][:200].lower():
        return r["text"]
    if r["status"] in (404, 410):
        return ""
    return None


def get_robots(base: str, research_headers: dict) -> tuple[str, dict]:
    """Read the published robots.txt. A refusal to *our* client is not the site's policy, so we retry
    with a browser user agent and, when SCRAPINGANT_API_KEY is set, through the ScrapingAnt API."""
    attempts = []
    r = fetch(f"{base}/robots.txt", research_headers, 1_000_000)
    attempts.append({"via": "declared bot UA", "status": r["status"], "error": r["error"]})
    body = _robots_body(r)
    via = "declared bot UA"
    if body is None:
        r = fetch(f"{base}/robots.txt", {**CHROME_HEADERS, "Accept": "text/plain,*/*"}, 1_000_000)
        attempts.append({"via": "Chrome UA", "status": r["status"], "error": r["error"]})
        body, via = _robots_body(r), "Chrome UA"
    key = os.environ.get("SCRAPINGANT_API_KEY")
    if body is None and key:
        try:
            a = requests.get("https://api.scrapingant.com/v2/extended",
                             params={"url": f"{base}/robots.txt", "browser": "false"},
                             headers={"x-api-key": key}, timeout=90)
            j = a.json() if a.status_code == 200 else {}
            status = j.get("status_code") or (None if a.status_code != 200 else 200)
            text = j.get("html") or j.get("text") or ""
            pre = re.search(r"<pre[^>]*>(.*?)</pre>", text, re.S | re.I)
            if pre:  # a plain-text file can come back wrapped in a minimal HTML page
                import html as _html
                text = _html.unescape(pre.group(1))
            attempts.append({"via": "ScrapingAnt API", "status": status, "error": None if a.status_code == 200 else f"api {a.status_code}"})
            body = _robots_body({"status": status, "text": text})
            via = "ScrapingAnt API"
        except (requests.RequestException, ValueError) as e:
            attempts.append({"via": "ScrapingAnt API", "status": None, "error": type(e).__name__})
    if body is None:
        basis, body = "unavailable", ""
    elif body == "":
        basis = "no robots.txt"
    else:
        basis = "parsed"
    meta = {"basis": basis, "via": via if basis != "unavailable" else None, "attempts": attempts,
            "status": attempts[0]["status"], "bytes": len(body)}
    return body, meta


def measure_http(domain: str) -> dict:
    base = f"{SCHEME}://{domain}"
    out: dict = {"domain": domain}
    research = {"User-Agent": RESEARCH_UA, "Accept": "*/*"}

    rtext, robots_meta = get_robots(base, research)
    out["robots"] = robots_meta
    parsed = rb.parse(rtext)
    basis = robots_meta["basis"]
    bots = {}
    for token, _, _ in AI_BOTS + CONTROL_BOTS:
        bots[token] = {"state": "unknown", "source": "unavailable", "rules": 0} if basis == "unavailable" else parsed.status(token)
    out["robots"]["bots"] = bots
    out["robots"]["legacy"] = {t: parsed.status(t)["state"] for t in LEGACY_TOKENS} if basis != "unavailable" else {}
    out["robots"]["sitemaps"] = parsed.sitemaps[:20]
    out["robots"]["content_signals"] = parsed.content_signals[:5]
    out["robots"]["cloudflare_managed"] = "Cloudflare Managed" in rtext or bool(parsed.content_signals)
    out["robots_txt"] = rtext[:200_000]

    out["home_chrome"] = page_summary(fetch(f"{base}/", CHROME_HEADERS))
    time.sleep(1)
    out["home_research"] = page_summary(fetch(f"{base}/", {"User-Agent": RESEARCH_UA, "Accept": "text/html,*/*"}))

    host = urlparse(out["home_chrome"]["final_url"] or base).netloc or domain
    l = fetch(f"{SCHEME}://{host}/llms.txt", research, 500_000)
    ctype = l["headers"].get("Content-Type", l["headers"].get("content-type", ""))
    is_text = (l["status"] == 200 and "html" not in ctype.lower() and "<html" not in l["text"][:500].lower()
               and l["text"].lstrip().startswith("#"))  # llms.txt spec: a Markdown file that opens with an H1
    out["llms_txt"] = {"status": l["status"], "present": is_text, "bytes": len(l["text"]) if is_text else 0}

    if parsed.sitemaps:
        out["sitemap"] = {"source": "robots.txt", "present": True, "count": len(parsed.sitemaps)}
    else:
        s = fetch(f"{SCHEME}://{host}/sitemap.xml", research, 300_000)
        ok = s["status"] == 200 and bool(re.search(r"<(urlset|sitemapindex)", s["text"][:5000]))
        known = ok or s["status"] in (404, 410) or (basis in ("parsed", "no robots.txt") and s["status"] == 200)
        out["sitemap"] = {"source": "/sitemap.xml", "present": ok if known else None, "status": s["status"]}

    dev = []
    root = registrable(domain)
    for sub in ("developer", "developers"):
        d = fetch(f"https://{sub}.{root}/", CHROME_HEADERS, 300_000)
        if d["status"] and d["status"] < 400:
            title = extract(d["text"])["title"]
            if re.search(r"api|developer", title, re.I):
                dev.append({"url": d["url"], "title": title})
    out["developer_portal_hint"] = dev
    return out


def measure_browser(domains: list[str], results: dict, concurrency: int = 4) -> None:
    import asyncio
    from playwright.async_api import async_playwright

    async def one(browser, domain):
        ctx = await browser.new_context(user_agent=CHROME_UA, locale="en-US", viewport={"width": 1366, "height": 900})
        page = await ctx.new_page()
        rec = {"status": None, "outcome": "error", "words": 0, "title": "", "error": None}
        try:
            resp = await page.goto(f"https://{domain}/", wait_until="load", timeout=45_000)
            await page.wait_for_timeout(4000)
            html = await page.content()
            text = await page.evaluate("() => document.body ? document.body.innerText : ''")
            words = len(re.findall(r"\w{2,}", text or ""))
            status = resp.status if resp else None
            cookies = [c["name"] for c in await ctx.cookies()]
            vendors = detect_vendors(resp.headers if resp else {}, cookies, html)
            rec = {"status": status, "outcome": classify_response(status, html, words), "words": words,
                   "title": (await page.title())[:200], "final_url": page.url, "error": None,
                   "vendors_bot": vendors["bot"], "vendors_edge": vendors["edge"]}
        except Exception as e:  # noqa: BLE001
            rec["error"] = type(e).__name__
        finally:
            await ctx.close()
        results[domain]["home_browser"] = rec

    async def main():
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            sem = asyncio.Semaphore(concurrency)

            async def guarded(d):
                async with sem:
                    await one(browser, d)
            await asyncio.gather(*(guarded(d) for d in domains))
            await browser.close()

    asyncio.run(main())


def js_dependence(raw_words: int, rendered_words: int, raw_ok: bool, rendered_ok: bool) -> str:
    if not (raw_ok and rendered_ok) or rendered_words < 30:
        return "unknown"
    ratio = raw_words / rendered_words
    if ratio >= 0.7:
        return "static"
    if ratio >= 0.3:
        return "partial"
    return "js-required"


def flatten(r: dict, meta: dict) -> dict:
    hc, hr, hb = r["home_chrome"], r["home_research"], r.get("home_browser", {})
    bots = r["robots"]["bots"]
    ai_tokens = [t for t, _, _ in AI_BOTS]
    blocked = [t for t in ai_tokens if bots[t]["state"] == "blocked"]
    vendors_bot = sorted(set(hc["vendors_bot"]) | set(hr["vendors_bot"]) | set(hb.get("vendors_bot", [])))
    vendors_edge = sorted(set(hc["vendors_edge"]) | set(hr["vendors_edge"]) | set(hb.get("vendors_edge", [])))
    row = {
        **meta,
        "robots_status": r["robots"]["status"], "robots_basis": r["robots"]["basis"], "robots_via": r["robots"]["via"],
        "ai_bots_blocked": len(blocked), "ai_bots_checked": len(ai_tokens),
        "ai_bots_blocked_list": " ".join(blocked),
        "content_signal": " | ".join(r["robots"]["content_signals"]),
        "home_chrome_status": hc["status"], "home_chrome_outcome": hc["outcome"], "home_chrome_words": hc["words"],
        "home_research_status": hr["status"], "home_research_outcome": hr["outcome"],
        "home_browser_status": hb.get("status"), "home_browser_outcome": hb.get("outcome", "skipped"),
        "home_browser_words": hb.get("words", 0),
        "js_dependence": js_dependence(hc["words"], hb.get("words", 0), hc["outcome"] in ("ok", "empty"), hb.get("outcome") == "ok"),
        "bot_vendor": " ".join(vendors_bot), "edge_vendor": " ".join(vendors_edge),
        "jsonld_types": " ".join((hc["jsonld_types"] or hb.get("jsonld_types", []))[:12]),
        "hydration_data": hc["hydration_data"],
        "sitemap": {True: "yes", False: "no", None: "unknown"}[r["sitemap"]["present"]], "llms_txt": r["llms_txt"]["present"],
        "developer_portal_hint": " ".join(d["url"] for d in r["developer_portal_hint"]),
    }
    for t in ai_tokens + [t for t, _, _ in CONTROL_BOTS]:
        row[f"robots_{t}"] = bots[t]["state"]
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sites", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    with open(a.sites, newline="") as f:
        sites = list(csv.DictReader(f))
    if a.limit:
        sites = sites[: a.limit]
    out = Path(a.out)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    started = dt.datetime.now(dt.timezone.utc)

    results: dict[str, dict] = {}
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(measure_http, s["domain"]): s["domain"] for s in sites}
        for fut in cf.as_completed(futs):
            d = futs[fut]
            results[d] = fut.result()
            print(f"http  {d:30s} robots={results[d]['robots']['basis']}/{results[d]['robots']['via']} home={results[d]['home_chrome']['outcome']}", flush=True)
    if not a.no_browser:
        measure_browser([s["domain"] for s in sites], results)
        for s in sites:
            print(f"chrome {s['domain']:30s} {results[s['domain']].get('home_browser', {}).get('outcome')}", flush=True)

    rows = []
    for s in sites:
        r = results[s["domain"]]
        (out / "raw" / f"{s['domain']}.json").write_text(json.dumps(r, indent=1, default=str))
        rows.append(flatten(r, s))
    with open(out / "sites.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    run = {
        "started_utc": started.isoformat(timespec="seconds"),
        "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "sites": len(rows), "python": platform.python_version(), "requests": requests.__version__,
        "runner": os.environ.get("RUNNER_NAME", platform.node()) if os.environ.get("GITHUB_ACTIONS") else "local",
        "github_run": os.environ.get("GITHUB_RUN_ID"),
        "research_user_agent": RESEARCH_UA, "chrome_user_agent": CHROME_UA,
        "browser_step": not a.no_browser,
    }
    (out / "run.json").write_text(json.dumps(run, indent=1))
    print(json.dumps(run))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
