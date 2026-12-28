# Changelog

## Unreleased

- The license is now Apache 2.0 instead of MIT, with a NOTICE file that credits Athul Iyju Jacob. Versions already released stay under MIT.
- Fix: a `Crawl-delay` (or any other unknown record) between two `User-agent` lines no longer splits the group, so a block shared by both agents is no longer missed. (#3)
- Fix: `max-image-preview:none` is no longer reported as a critical noindex. Robots meta and `X-Robots-Tag` directives are now compared as whole tokens, with an optional bot-name prefix. (#4)
- Fix: a UTF-8 byte order mark at the start of robots.txt no longer hides the first `User-agent` group, so a block on that agent is reported. (#5)
- Fix: a self-closing `<svg />`, `<iframe />` or `<script />` no longer hides the rest of the page from the parser. (#6)
- Fix: added Amzn-SearchBot, Amzn-User, Meta-WebIndexer, MistralAI-Index and MistralAI-Training to the crawler registry, and moved Amazonbot from search to training. (#7)

## 1.0.2 (2026-12-11)

- Fix: a live-site audit no longer scans the homepage twice. A start URL without a trailing slash, ending in `/index.html`, or reached through a redirect was counted as a separate page, which inflated the page count and raised a false STR008 (duplicate titles).
- Fix: sites that redirect `http` to `https` or the bare domain to `www` are now crawled in full; their sitemap URLs were previously filtered out, leaving only the homepage.
- `&amp;` in sitemap URLs is decoded before fetching.

## 1.0.1 (2026-12-08)

- Minimum Python is now 3.10, tested on Ubuntu, Windows and macOS (GitHub's current Ubuntu runner no longer ships 3.8 or 3.9)
- GitHub Action and CI moved to Node 24 action versions (`actions/setup-python@v6`, `actions/checkout@v5`)
- Brand detection skips generic titles such as "Home" or "Loading..."
- README screenshots, CI badge pinned to `main`

## 1.0.0 (2026-12-08)

First public release.

- Zero-dependency Python CLI: `audit`, `llms`, `bots`
- 40 rules across crawler access, extractability, entity & trust and citability
- 20 AI agents classified as search, user or training, with RFC 9309 robots.txt matching
- JS-shell detection, `noindex` / `nosnippet` / `X-Robots-Tag` checks, CDN/WAF differential probe
- Score with category weights and gates; text, Markdown and JSON reports; `--fail-under` for CI
- `llms.txt` generator
- Agent Skill with audit, fix, probe and CI modes, rule canon, fix recipes and answer-share method
- Claude Code plugin marketplace manifest and GitHub Action
