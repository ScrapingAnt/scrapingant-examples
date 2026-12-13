"""Minimal RFC 9309 robots.txt parser with Google-style matching.

- Groups start at one or more consecutive `User-agent` lines.
- A crawler obeys the groups whose user-agent equals its product token
  (case-insensitive); all matching groups are merged. If none match it obeys `*`.
- The most specific (longest) matching rule wins; `Allow` wins a tie.
- `*` and `$` wildcards are supported in paths.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Group:
    agents: list[str] = field(default_factory=list)
    rules: list[tuple[str, str]] = field(default_factory=list)  # (allow|disallow, path)


@dataclass
class Robots:
    groups: list[Group]
    sitemaps: list[str]
    content_signals: list[str]
    other_lines: dict[str, int]

    def group_for(self, token: str) -> tuple[list[tuple[str, str]], str]:
        """Return (rules, source) where source is 'named', 'wildcard' or 'none'."""
        t = token.lower()
        named = [r for g in self.groups if t in g.agents for r in g.rules]
        if any(t in g.agents for g in self.groups):
            return named, "named"
        wild = [r for g in self.groups if "*" in g.agents for r in g.rules]
        if any("*" in g.agents for g in self.groups):
            return wild, "wildcard"
        return [], "none"

    def can_fetch(self, token: str, path: str = "/") -> bool:
        rules, _ = self.group_for(token)
        return is_allowed(rules, path)

    def status(self, token: str, sample_paths: tuple[str, ...] = ("/",)) -> dict:
        """Classify a token as blocked / partial / allowed and say where the rule came from.

        blocked - `/` is disallowed
        partial - `/` is allowed, but a group naming this token disallows some paths
        allowed - `/` is allowed and the token gets only the generic `*` rules (or none)
        """
        rules, source = self.group_for(token)
        root_ok = is_allowed(rules, "/")
        has_disallow = source == "named" and any(k == "disallow" and p for k, p in rules)
        if not root_ok:
            state = "blocked"
        elif has_disallow:
            state = "partial"
        else:
            state = "allowed"
        return {"state": state, "source": source, "rules": len(rules)}


def _pattern_to_regex(path: str) -> re.Pattern:
    anchored = path.endswith("$")
    if anchored:
        path = path[:-1]
    parts = [re.escape(p) for p in path.split("*")]
    rx = ".*".join(parts)
    return re.compile("^" + rx + ("$" if anchored else ""))


def is_allowed(rules: list[tuple[str, str]], path: str) -> bool:
    best_len, best_allow = -1, True
    for kind, pattern in rules:
        if not pattern:  # empty Disallow means allow everything; empty Allow is a no-op
            continue
        if _pattern_to_regex(pattern).match(path):
            length = len(pattern)
            allow = kind == "allow"
            if length > best_len or (length == best_len and allow):
                best_len, best_allow = length, allow
    return best_allow


def parse(text: str) -> Robots:
    groups: list[Group] = []
    sitemaps: list[str] = []
    signals: list[str] = []
    other: dict[str, int] = {}
    current: Group | None = None
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key, value = key.strip().lower(), value.strip()
        if key in ("user-agent", "useragent"):
            agent = value.split("/")[0].strip().lower()
            if current is None or not last_was_agent:
                current = Group()
                groups.append(current)
            current.agents.append(agent)
            last_was_agent = True
            continue
        last_was_agent = False
        if key in ("allow", "disallow"):
            if current is not None:
                current.rules.append((key, value))
        elif key == "sitemap":
            sitemaps.append(value)
        elif key == "content-signal":
            signals.append(value)
        else:
            other[key] = other.get(key, 0) + 1
    return Robots(groups, sitemaps, signals, other)
