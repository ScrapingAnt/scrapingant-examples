"""What the conversion keeps and removes, checked on the fixture's Markdown."""
import re
from _common import FIXTURE, cached, require_key

require_key()
info, md = cached("fixture", "markdown", FIXTURE)
lines = md.splitlines()
checks = [
    ("navigation link text present", "Reviews" in md and "Pricing" in md),
    ("cookie banner text present", "COOKIE-SENTINEL-2b8e" in md),
    ("aside (sponsored) text present", "ASIDE-SENTINEL-5d6f" in md),
    ("footer text present", "FOOTER-SENTINEL-4a2c" in md),
    ("script body absent", "SCRIPT-SENTINEL-7f3a" not in md),
    ("noscript text absent", "NOSCRIPT-SENTINEL-9c1d" not in md),
    ("h1 as '# '", any(l.startswith("# Ant Farm Deluxe review") for l in lines)),
    ("h2 as '## '", any(l.startswith("## ") for l in lines)),
    ("inline link kept as [text](href)", re.search(r"\[harvester ant care\s+guide\]\(/guides/harvester-ants\)", md) is not None),
    ("table as pipe rows", any("---|---" in l for l in lines)),
    ("image kept as ![alt](src)", "![Ant Farm Deluxe with two chambers and a magnifier](" in md),
    ("code block indented 4 spaces, no fence", any(l.startswith("    def feed(day):") for l in lines) and "```" not in md),
    ("blockquote as '> '", any(l.startswith("> Tunnels") for l in lines)),
]
for label, ok in checks:
    print(f"{'ok ' if ok else 'NO '} {label}")
print("lines:", len(lines), "| characters:", len(md), "| lines over 78 chars:", sum(1 for l in lines if len(l) > 78))

