"""AI crawler and agent user-agent tokens checked in robots.txt.

Tokens and purposes follow each vendor's published documentation as of Dec 2026.
`kind` groups them by what the bot does:
  training - collects data for model training (or is a training opt-out token)
  search   - indexes pages for an AI search or answer product
  user     - fetches a page live because a user asked an assistant to
"""

AI_BOTS = [
    # token, vendor, kind
    ("GPTBot", "OpenAI", "training"),
    ("ClaudeBot", "Anthropic", "training"),
    ("Google-Extended", "Google", "training"),
    ("Applebot-Extended", "Apple", "training"),
    ("CCBot", "Common Crawl", "training"),
    ("meta-externalagent", "Meta", "training"),
    ("Bytespider", "ByteDance", "training"),
    ("Amazonbot", "Amazon", "training"),
    ("OAI-SearchBot", "OpenAI", "search"),
    ("Claude-SearchBot", "Anthropic", "search"),
    ("PerplexityBot", "Perplexity", "search"),
    ("DuckAssistBot", "DuckDuckGo", "search"),
    ("ChatGPT-User", "OpenAI", "user"),
    ("Claude-User", "Anthropic", "user"),
    ("Perplexity-User", "Perplexity", "user"),
    ("MistralAI-User", "Mistral", "user"),
]

# Older or secondary tokens that still appear in many robots.txt files.
# Recorded in the raw output, not used in the headline charts.
LEGACY_TOKENS = ["anthropic-ai", "Claude-Web", "cohere-ai", "Diffbot", "Omgilibot", "ImagesiftBot", "Timpibot"]

# Search-engine crawlers, recorded as a control group.
CONTROL_BOTS = [("Googlebot", "Google", "control"), ("Bingbot", "Microsoft", "control")]

KIND_LABELS = {"training": "Training crawlers", "search": "AI search crawlers", "user": "User-triggered agents"}
