#!/usr/bin/env python3
"""Merge Sukka's AI + Apple Intelligence rulesets, the yfamilys.com Copilot /
Manus lists, and the built-in Muse (Meta) / Pickle sections into one Surge
ruleset, with every Google / Gemini / DeepMind / AI Studio / NotebookLM rule
removed.

Upstream sources (SukkaW + yfamilys.com):
  https://ruleset.skk.moe/List/non_ip/ai.conf
  https://ruleset.skk.moe/List/non_ip/apple_intelligence.conf
  https://yfamilys.com/rule/Copilot.list
  https://yfamilys.com/rule/Manus.list

Built-in sections (STATIC_SECTIONS, never dropped by the daily cron run):
  Muse (Meta)          - muse.ai, museai.com, metaaivm.com, metaaiusercontent.com, ...
  Pickle (Pickle, Inc.) - pickle.com

Output: ai_no_google.conf (written only when the rule lines actually change,
so the daily cron run does not create empty-diff commits or touch the
timestamp for nothing).
"""

from __future__ import annotations

import argparse
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

SOURCES = [
    (
        "AIGC (OpenAI / Claude / Grok / Perplexity / Cursor / Windsurf ...)",
        "https://ruleset.skk.moe/List/non_ip/ai.conf",
    ),
    (
        "Apple Intelligence",
        "https://ruleset.skk.moe/List/non_ip/apple_intelligence.conf",
    ),
    (
        "Copilot (yfamilys.com)",
        "https://yfamilys.com/rule/Copilot.list",
    ),
    (
        "Manus (yfamilys.com)",
        "https://yfamilys.com/rule/Manus.list",
    ),
]

# Built-in sections appended after the fetched upstream lists and merged through
# the same is_excluded() / dedupe path, so they survive every daily cron rebuild.
STATIC_SECTIONS = [
    (
        "Muse (Meta)",
        [
            "DOMAIN-SUFFIX,muse.ai",
            "DOMAIN-SUFFIX,museai.com",
            "DOMAIN-SUFFIX,metaaivm.com",
            "DOMAIN-SUFFIX,metaaiusercontent.com",
            "DOMAIN-SUFFIX,ecto1usercontent.com",
            "DOMAIN,hatch.ecto1.ai",
            "DOMAIN,node.hatch.one",
            "DOMAIN-SUFFIX,customer.prod.willow606.com",
            "DOMAIN,meta-ohttp-relay-prod.fastly-edge.com",
            "DOMAIN,meta-ohttp-config-prod.fastly-edge.com",
        ],
    ),
    (
        "Pickle (Pickle, Inc.)",
        [
            "DOMAIN-SUFFIX,pickle.com",
        ],
    ),
]

OUTPUT = "ai_no_google.conf"
UA = "Mozilla/5.0 (compatible; surge-ai-ruleset/1.0; +https://github.com/07yixi/surge-)"
# yfamilys.com sits behind Cloudflare and rejects plain/bot user agents (403 / challenge),
# so its list is requested with a normal browser User-Agent (same approach as merge.yml).
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
TZ = timezone(timedelta(hours=8))

# Sukka's watermark line, present in every ruleset he publishes.
WATERMARK = "7h15.rul353t.1s.m4d3.by.sukk4w.skk.moe"

# Any rule whose text contains one of these is dropped.
EXCLUDE_KEYWORDS = [
    "google",        # *.google.com, googleapis.com, googleusercontent.com, clients6.google.com ...
    "gemini",
    "bard",
    "deepmind",
    "aistudio",
    "makersuite",
    "notebooklm",
    "antigravity",
    "jules",
    "generativeai",
    "googleapis",
    "clients6.google",
    "ai.google.dev",
]

VALID_PREFIXES = (
    "DOMAIN,",
    "DOMAIN-SUFFIX,",
    "DOMAIN-KEYWORD,",
    "DOMAIN-WILDCARD,",
    "DOMAIN-REGEX,",
    "DOMAIN-SET,",
    "IP-CIDR,",
    "IP-CIDR6,",
    "IP-ASN,",
    "URL-REGEX,",
    "USER-AGENT,",
    "PROCESS-NAME,",
    "AND,",
    "OR,",
    "NOT,",
    "RULE-SET,",
)

MIN_RULES = 20  # refuse to overwrite the output with an obviously broken upstream


def fetch(url: str, attempts: int = 3) -> str:
    last_err: Exception | None = None
    for i in range(attempts):
        try:
            ua = BROWSER_UA if "yfamilys.com" in url else UA
            req = urllib.request.Request(url, headers={"User-Agent": ua})
            with urllib.request.urlopen(req, timeout=30) as resp:
                if resp.status != 200:
                    raise urllib.error.HTTPError(url, resp.status, "bad status", resp.headers, None)
                return resp.read().decode("utf-8")
        except Exception as err:  # noqa: BLE001 - retried below
            last_err = err
            time.sleep(2 * (i + 1))
    raise SystemExit(f"ERROR: could not fetch {url}: {last_err}")


def is_excluded(line: str) -> bool:
    low = line.lower()
    if WATERMARK in low:
        return True
    return any(keyword in low for keyword in EXCLUDE_KEYWORDS)


def parse(content: str) -> list[str]:
    rules: list[str] = []
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue  # comments, blank lines, "#####" frames, $content-hash
        if is_excluded(line):
            continue
        if not line.startswith(VALID_PREFIXES):
            print(f"  skip (unknown rule type): {line}", file=sys.stderr)
            continue
        rules.append(line)
    return rules


def build_rules() -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    seen: set[str] = set()
    for title, url in SOURCES:
        kept: list[str] = []
        dropped = 0
        for rule in parse(fetch(url)):
            if rule in seen:
                continue
            seen.add(rule)
            kept.append(rule)
        sections[title] = kept
        print(f"  {url}: kept {len(kept)} rule(s)")
    for title, rules in STATIC_SECTIONS:
        kept = []
        for rule in rules:
            if is_excluded(rule):
                continue
            if rule in seen:
                continue
            seen.add(rule)
            kept.append(rule)
        sections[title] = kept
        print(f"  built-in {title}: kept {len(kept)} rule(s)")
    return sections


def render(sections: dict[str, list[str]], total: int) -> str:
    now = datetime.now(TZ).strftime("%Y-%m-%d %H:%M (UTC+08:00)")
    out: list[str] = []
    out.append("#########################################")
    out.append("# AI & Apple Intelligence & Copilot & Manus & Muse & Pickle Ruleset (all Google / Gemini rules removed)")
    out.append("#")
    out.append("# Sources (merged, deduplicated, Google/Gemini stripped):")
    for _, url in SOURCES:
        out.append(f"#   - {url}")
    out.append("# Built-in sections (from STATIC_SECTIONS in scripts/update_ai_no_google.py):")
    for title, _ in STATIC_SECTIONS:
        out.append(f"#   - {title}")
    out.append("#")
    out.append("# Upstream rules: (c) SukkaW, AGPL 3.0 - https://ruleset.skk.moe")
    out.append("#   Copilot & Manus rules from yfamilys.com - https://yfamilys.com/rule/")
    out.append(f"# Rules: {total}")
    out.append(f"# Updated: {now}")
    out.append("# Machine-generated by scripts/update_ai_no_google.py - do not edit by hand.")
    out.append("#########################################")
    for title, rules in sections.items():
        if not rules:
            continue
        out.append("")
        out.append(f"# --- {title} ---")
        out.extend(rules)
    out.append("")
    return "\n".join(out)


def existing_rules(path: str) -> list[str]:
    try:
        with open(path, encoding="utf-8") as fh:
            content = fh.read()
    except FileNotFoundError:
        return []
    return [ln.strip() for ln in content.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("-o", "--output", default=OUTPUT)
    parser.add_argument("--dry-run", action="store_true", help="print stats without writing")
    args = parser.parse_args()

    print("Fetching upstream rulesets ...")
    sections = build_rules()
    all_rules = [rule for rules in sections.values() for rule in rules]
    total = len(all_rules)

    if total < MIN_RULES:
        raise SystemExit(f"ERROR: only {total} rules parsed (< {MIN_RULES}); refusing to write output")

    leaked = [rule for rule in all_rules if is_excluded(rule)]
    if leaked:  # should be impossible, kept as a hard guarantee
        raise SystemExit(f"ERROR: {len(leaked)} Google/watermark rule(s) survived filtering: {leaked}")

    old = existing_rules(args.output)
    changed = old != all_rules

    if args.dry_run:
        print(f"Total {total} rules. Changed vs {args.output}: {changed}")
        for rule in all_rules:
            print(rule)
        return 0

    if not changed:
        print(f"No rule changes ({total} rules); {args.output} left untouched.")
        return 0

    with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render(sections, total))
    print(f"Wrote {args.output}: {total} rules (was {len(old)}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
