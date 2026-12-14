# AI Agent Access Index

Code and data behind the ScrapingAnt blog series "How open are the top 100 sites in <industry> to AI agents?".
For each industry it picks the 100 most visited sites, then records public facts an AI agent or scraper runs into:

| Signal | How it is measured | Output column |
|---|---|---|
| AI bots blocked in robots.txt | The published robots.txt, read with the declared bot user agent, then a Chrome user agent, then through the ScrapingAnt API if both are refused (a refusal to our client says nothing about the site's policy; sites that stay unreadable are `unknown` and left out of robots.txt percentages). RFC 9309 parsing with Google-style longest-match rules, for 16 AI user agents in three groups: training crawlers, AI search crawlers, user-triggered agents (`ai_access/bots.py`). `blocked` = `/` disallowed, `partial` = a group naming the bot disallows some paths, `allowed` = only generic `*` rules apply | `robots_<Bot>`, `ai_bots_blocked` |
| Content-Signal | `Content-Signal:` lines in robots.txt (e.g. `ai-train=no`) | `content_signal` |
| Anti-bot vendor | Headers, cookie names and challenge-page markers of Cloudflare, Akamai, DataDome, HUMAN (PerimeterX), Imperva, Kasada, AWS WAF, Vercel, F5 (`ai_access/fingerprints.py`). Bot-product evidence (`bot_vendor`) is kept apart from plain CDN presence (`edge_vendor`) | `bot_vendor`, `edge_vendor` |
| What a client gets | Homepage fetched three ways from the same machine: plain HTTP client with a Chrome user agent, plain HTTP client with a declared bot user agent, headless Chrome. Each result is `ok`, `empty` (2xx with under 50 words: a JavaScript shell or silent interstitial), `challenge`, `blocked` (401/403/429/451) or `error` | `home_*_outcome` |
| JavaScript dependence | Words in the raw HTML vs words after headless Chrome renders the page: `static` >= 70%, `partial` 30-70%, `js-required` < 30% | `js_dependence` |
| Machine-readable entry points | Sitemap in robots.txt or at `/sitemap.xml` (`unknown` when neither could be read), JSON-LD types on the homepage, `/llms.txt` (must be Markdown opening with `#`), a `developer.` / `developers.` portal | `sitemap`, `jsonld_types`, `llms_txt`, `developer_portal_hint` |

## How the 100 sites are chosen
1. `industries/<name>/candidates.csv` pools the public worldwide top-50 lists for the industry's categories on Similarweb's "Top Websites" pages (sources and exclusions in that folder's README).
2. `select_sites.py` keeps candidates present in the [Tranco](https://tranco-list.eu/) top-1M list, folds regional domains of one brand into its best-ranked domain, orders by Tranco rank and keeps the first 100. The Tranco list ID is saved in `selection.json`, so the cut can be reproduced.

## Run it
```bash
cd examples/ai-agent-access-index
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt && python -m playwright install chromium
./run.sh ecommerce "online stores"
```
Results land in `results/<industry>/<date>/`: `sites.csv` (one row per site), `raw/<domain>.json` (robots.txt text, kept headers, cookie names, vendor evidence), `run.json`, `summary.json` and `charts/*.png`, including `charts/cover.png`, the 1200x630 blog cover for the industry's post (`cover.py` redraws it alone).
Published runs come from the `AI Agent Access Index` GitHub Actions workflow (GitHub-hosted runner, cloud data-center IP), the same kind of network AI agents run from.

## Politeness
At most 8 requests per site, one at a time per site: robots.txt, the homepage twice, `/llms.txt`, `/sitemap.xml` (only when robots.txt names no sitemap), two developer-portal probes and one headless Chrome page load. The declared user agent is `ScrapingAntResearch/1.0` with a link to this folder. Page bodies are not stored.

## Limits
- Only the homepage is fetched; product, search and listing pages are often protected harder.
- A missing fingerprint does not mean a site has no bot protection.
- One run from one network on one day; results from home or mobile IPs differ.
- robots.txt is a request, not an access control; user-triggered agents may not consult it.
- The developer-portal probe is a hint, checked by hand before it is quoted.

Data is published under CC BY 4.0: cite "ScrapingAnt AI Agent Access Index" with a link to the post or this folder.
