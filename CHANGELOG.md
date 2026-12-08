# Changelog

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
