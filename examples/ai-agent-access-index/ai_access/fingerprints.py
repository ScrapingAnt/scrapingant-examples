"""Detect CDN / bot-management vendors and challenge pages from one HTTP response.

Detection only sees what a vendor exposes in headers, cookies and the HTML it returns.
Absence of a fingerprint does not mean a site has no bot protection.
"""
from __future__ import annotations

import re

# vendor -> (layer, header checks, cookie-name prefixes, body markers)
# layer: "bot" = bot-management product evidence, "edge" = CDN/WAF presence only
VENDORS = {
    "Cloudflare": {
        "edge_headers": {"server": r"cloudflare", "cf-ray": r"."},
        "bot_cookies": ["__cf_bm", "cf_clearance", "__cflb"],
        "bot_headers": {"cf-mitigated": r"challenge"},
        "body": [r"challenges\.cloudflare\.com", r"/cdn-cgi/challenge-platform/", r"<title>Just a moment\.\.\.</title>", r"cf-chl-"],
    },
    "Akamai": {
        "edge_headers": {"server": r"akamai", "akamai-grn": r".", "x-akamai-transformed": r".", "akamai-cache-status": r"."},
        "bot_cookies": ["_abck", "bm_sz", "ak_bmsc", "bm_sv", "bm_mi"],
        "bot_headers": {},
        "body": [r"errors\.edgesuite\.net", r"/akam/\d+/", r"sec-if-cpt-container", r"_sec/cp_challenge"],
    },
    "DataDome": {
        "edge_headers": {},
        "bot_cookies": ["datadome"],
        "bot_headers": {"x-datadome": r".", "x-dd-b": r".", "x-datadome-cid": r"."},
        "body": [r"captcha-delivery\.com", r"js\.datadome\.co", r"datadome"],
    },
    "HUMAN": {
        "edge_headers": {},
        "bot_cookies": ["_px", "_pxhd", "_pxvid", "pxcts"],
        "bot_headers": {},
        "body": [r"px-captcha", r"client\.perimeterx\.net", r"/_px\d?/", r"window\._pxAppId", r"captcha\.px-cdn\.net"],
    },
    "Imperva": {
        "edge_headers": {"x-cdn": r"imperva|incapsula", "x-iinfo": r"."},
        "bot_cookies": ["incap_ses_", "visid_incap_", "nlbi_", "reese84"],
        "bot_headers": {},
        "body": [r"_Incapsula_Resource", r"Incapsula incident", r"imperva"],
    },
    "Kasada": {
        "edge_headers": {},
        "bot_cookies": ["KP_UIDz", "kpsdk"],
        "bot_headers": {"x-kpsdk-ct": r".", "x-kpsdk-r": r".", "x-kpsdk-c": r"."},
        "body": [r"kpsdk", r"/149e9513-01fa-4fb0-aad4-566afd725d1b/"],
    },
    "AWS": {
        "edge_headers": {"x-amz-cf-id": r".", "server": r"cloudfront|awselb", "x-amzn-requestid": r"."},
        "bot_cookies": ["aws-waf-token"],
        "bot_headers": {"x-amzn-waf-action": r"."},
        "body": [r"token\.awswaf\.com", r"awswaf", r"challenge\.compact\.js"],
    },
    "Fastly": {
        "edge_headers": {"x-served-by": r"cache-", "x-fastly-request-id": r".", "fastly-restarts": r"."},
        "bot_cookies": [],
        "bot_headers": {},
        "body": [],
    },
    "Vercel": {
        "edge_headers": {"server": r"vercel", "x-vercel-id": r"."},
        "bot_cookies": ["_vcrcs"],
        "bot_headers": {"x-vercel-mitigated": r"challenge"},
        "body": [r"vercel security checkpoint"],
    },
    "F5": {
        "edge_headers": {"server": r"big-?ip"},
        "bot_cookies": ["TS01", "BIGipServer"],
        "bot_headers": {},
        "body": [r"the requested url was rejected\. please consult with your administrator"],
    },
    "Azure Front Door": {
        "edge_headers": {"x-azure-ref": r".", "x-fd-int-roxy-purgeid": r"."},
        "bot_cookies": [],
        "bot_headers": {},
        "body": [],
    },
    "Google Cloud": {
        "edge_headers": {"via": r"1\.1 google", "server": r"^gws$|google frontend"},
        "bot_cookies": [],
        "bot_headers": {},
        "body": [],
    },
}

CHALLENGE_MARKERS = [
    r"<title>Just a moment\.\.\.</title>",
    r"/cdn-cgi/challenge-platform/",
    r"captcha-delivery\.com",
    r"px-captcha",
    r"_Incapsula_Resource",
    r"token\.awswaf\.com",
    r"vercel security checkpoint",
    r"sec-if-cpt-container",
    r"press (&amp;|&) hold",
    r"are you a (human|robot)",
    r"verify(ing)? you are (a )?human",
    r"please enable (javascript and )?cookies to continue",
    r"<title>access denied</title>",
    r"errors\.edgesuite\.net",
    r"the requested url was rejected",
    r"request unsuccessful\. incapsula incident",
    r"kpsdk",
]

_challenge_rx = re.compile("|".join(CHALLENGE_MARKERS), re.I)


def _hdr(headers: dict[str, str]) -> dict[str, str]:
    return {k.lower(): str(v) for k, v in headers.items()}


def detect_vendors(headers: dict[str, str], cookie_names: list[str], body: str) -> dict:
    """Return {"edge": [...], "bot": [...], "evidence": {vendor: [...]}}."""
    h = _hdr(headers)
    body_l = body[:400_000] if body else ""
    edge, bot, evidence = [], [], {}
    for vendor, spec in VENDORS.items():
        ev = []
        for name, rx in spec["edge_headers"].items():
            if name in h and re.search(rx, h[name], re.I):
                ev.append(f"header:{name}")
        bot_ev = []
        for name, rx in spec["bot_headers"].items():
            if name in h and re.search(rx, h[name], re.I):
                bot_ev.append(f"header:{name}")
        for prefix in spec["bot_cookies"]:
            if any(c.startswith(prefix) for c in cookie_names):
                bot_ev.append(f"cookie:{prefix}")
        for rx in spec["body"]:
            if re.search(rx, body_l, re.I):
                bot_ev.append(f"body:{rx}")
                break
        if ev or bot_ev:
            evidence[vendor] = ev + bot_ev
            edge.append(vendor)
            if bot_ev:
                bot.append(vendor)
    return {"edge": edge, "bot": bot, "evidence": evidence}


def classify_response(status: int | None, body: str, words: int, error: str | None = None) -> str:
    """ok | empty | challenge | blocked | error"""
    if error or status is None:
        return "error"
    if body and _challenge_rx.search(body[:400_000]):
        # big real pages sometimes embed a vendor script; only call it a challenge
        # when the page carries little readable text
        if words < 150 or status >= 400:
            return "challenge"
    if status in (401, 403, 405, 406, 429, 451) or (status == 503 and words < 150):
        return "blocked"
    if status >= 400:
        return "error"
    if words < 50:
        # 2xx with almost no readable text: a JavaScript shell or a silent interstitial
        return "empty"
    return "ok"
