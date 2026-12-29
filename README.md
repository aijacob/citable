<p align="center"><img src="docs/banner.svg" alt="citable: make your site the source AI answers cite" width="100%"></p>

<p align="center">
  <a href="LICENSE"><img alt="Apache 2.0 license" src="https://img.shields.io/badge/license-Apache_2.0-f4f1ea?style=flat-square"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-f4f1ea?style=flat-square">
  <img alt="zero dependencies" src="https://img.shields.io/badge/dependencies-0-ff7a1a?style=flat-square">
  <img alt="Agent Skill" src="https://img.shields.io/badge/Agent%20Skill-Claude%20Code%20%7C%20claude.ai-ff7a1a?style=flat-square">
  <a href="https://github.com/aijacob/citable/actions"><img alt="ci" src="https://img.shields.io/github/actions/workflow/status/aijacob/citable/ci.yml?branch=main&style=flat-square&label=ci"></a>
</p>

# citable

**A GEO audit for AI answer engines.** citable checks whether ChatGPT search, Perplexity, Claude, Gemini, Google AI Overviews and Microsoft Copilot can actually **crawl**, **read** and **cite** your website, scores it, and writes the fixes.

It ships three ways from one repo:

- **An Agent Skill** for Claude Code and claude.ai that runs the audit, does the judgment pass a script can't, and patches your site.
- **A zero-dependency CLI** (one Python file, standard library only) for any terminal or agent.
- **A GitHub Action** that fails the build when a deploy would make you invisible to AI search.

```bash
python3 citable.py audit https://yoursite.com
```

<p align="center"><img src="docs/screenshots/audit-terminal.png" alt="citable audit output: score 49/100 grade F, AI search crawlers blocked and an empty JavaScript shell, with a fix for every finding" width="100%"></p>

## Why

Most sites that never show up in AI answers aren't losing on content. They're losing on plumbing nobody checks:

- A "block AI bots" robots.txt snippet that also blocks **OAI-SearchBot**, **Claude-SearchBot** and **PerplexityBot**, the agents that put you *in* answers, not just the ones that train models.
- A React or Vue SPA whose HTML is an empty `<div id="root">`. Most AI crawlers don't run JavaScript, so they see a blank page.
- A CDN bot-protection setting that quietly serves AI agents a 403 or a challenge page.
- `nosnippet` left on from staging. No schema, so the engine can't tell who you are. The answer to the page's question sitting in paragraph six, under three paragraphs of "cutting-edge solutions".

SEO tools check some of this for Google. citable checks it for **every AI answer engine at once**, per agent, and explains each finding in terms of what it costs you.

## What it checks

| Category | Weight | Checks |
|---|---:|---|
| **Crawler access** | 30% | robots.txt per AI agent (25 agents, search vs user vs training, RFC 9309 group matching), JS-only shells, `noindex` / `nosnippet` / `X-Robots-Tag`, CDN/WAF differential blocking (`--probe-bots`), sitemap, canonicals, error pages, `llms.txt` |
| **Extractability** | 25% | answer-first opening paragraph, one H1, heading outline, question-shaped headings, walls of text, lists and tables, titles, descriptions, duplicates, `lang`, alt text |
| **Entity & trust** | 25% | JSON-LD validity, Organization/Person entity with `sameAs`, Article author and dates, visible bylines, freshness, Open Graph |
| **Citability** | 20% | brand named in the homepage opening, a liftable "X is a..." definition, hype density, concrete facts per 1,000 words, outbound source citations |

**Gates.** If AI search agents are blocked, the whole site is disallowed, or pages render empty without JavaScript, the score is capped at 49. Nothing else matters until those are fixed.

**Training crawlers are not a bug.** Blocking GPTBot, ClaudeBot or Google-Extended is reported as info, never penalised. It stops model training, not AI search citations. citable respects that choice.

All 40 rules, with the reasoning and fix for each: [`references/rules.md`](skills/citable/references/rules.md).

## Quick start

### Claude Code (plugin)

```bash
claude plugin marketplace add aijacob/citable
claude plugin install citable@citable
```

Then in any session: *"Run citable on ./dist"*, *"Why doesn't ChatGPT cite us? https://yoursite.com"*, or `/citable:citable`.

### claude.ai (skill upload)

Download `citable.skill` from the [latest release](https://github.com/aijacob/citable/releases), then upload it from the Skills section of claude.ai settings. Ask Claude to audit a URL or an uploaded site export.

### Any Agent Skills client

Copy `skills/citable/` into your agent's skills folder (for Claude Code: `~/.claude/skills/citable/`).

### CLI only

No install. Python 3.10+ on macOS, Linux or Windows.

```bash
curl -O https://raw.githubusercontent.com/aijacob/citable/main/skills/citable/scripts/citable.py

python3 citable.py audit https://yoursite.com                  # live site, up to 25 pages
python3 citable.py audit ./dist --base-url https://yoursite.com # built folder, up to 200 pages
python3 citable.py audit https://yoursite.com --probe-bots      # also test CDN/WAF blocking
python3 citable.py audit ./dist --format md --out report.md     # markdown report
python3 citable.py audit ./dist --format json                   # machine-readable
python3 citable.py audit ./dist --fail-under 75                 # exit 1 below 75
python3 citable.py llms ./dist --base-url https://yoursite.com > llms.txt
python3 citable.py bots                                         # the agents citable checks
```

On Windows, use `py` instead of `python3`.

### GitHub Action

```yaml
- run: npm run build
- uses: aijacob/citable@v1.0.2
  with:
    target: dist
    base-url: https://yoursite.com
    fail-under: 75
```

The full report lands in the job summary. Outputs: `score`, `grade`.

## Screenshots

**Before and after.** The same site, before and after applying the fixes citable wrote.

<p align="center"><img src="docs/screenshots/before-after.png" alt="Before: 49/100 grade F with OAI-SearchBot and PerplexityBot blocked. After fixes: 100/100 grade A with all AI answer crawlers allowed" width="100%"></p>

**In CI.** The GitHub Action writes the full report, including the per-agent crawler matrix, to the job summary and fails the build below your threshold.

<p align="center"><img src="docs/screenshots/ci-summary.png" alt="citable job summary in GitHub Actions: category scores, AI crawler access table per agent, and findings with fixes" width="70%"></p>

Full markdown report: [`docs/sample-report.md`](docs/sample-report.md).

## What the skill adds on top of the CLI

The detector handles what can be measured. The skill makes Claude do what can't:

1. **Triage**: gates first, then impact over effort across all pages.
2. **Judgment pass** on your key pages: the one question each page should be cited for, whether the opening answers it, whether the brand is unambiguous, which three sentences a model would lift and whether they're specific.
3. **Patches** filled with your real data: robots.txt, JSON-LD, meta tags, `llms.txt`, and rewritten answer-first openings ([`fix-recipes.md`](skills/citable/references/fix-recipes.md)).
4. **Fix mode** edits your source templates, rebuilds, re-runs the audit and reports before and after.
5. **Answer-share probe**: a repeatable method to measure how often AI engines mention and cite you versus competitors, as a baseline to re-run after fixes ([`answer-share.md`](skills/citable/references/answer-share.md)).

## What citable is not

- **Not a ranking guarantee.** It removes the reasons an engine can't or won't cite you. It can't force inclusion.
- **Not a keyword tool.** It never suggests writing for bots. Every fix should make the page better for people too.
- **Not a scraper.** Use `--probe-bots` only on sites you own or are authorised to test. The probe sends one request per agent to one URL.
- **Not hype about llms.txt.** It's checked and generated, but weighted low, because engine adoption is still limited.

## How it works

- **robots.txt** is parsed per [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309): exact product-token group matching with fallback to `*`, longest-match wins, Allow wins ties, `*` and `$` wildcards. Python's built-in `robotparser` uses substring matching and first-match order, which gets AI agents like `Applebot` vs `Applebot-Extended` wrong.
- **Pages** come from your sitemap, then internal links (live mode), or every `.html` file in a build folder.
- **Content pages** are pages with 300+ words or article markup. Structure, trust and citability rules run on those.
- **The agent registry** is a plain list at the top of `citable.py`, verified against operator docs. See [`ai-crawlers.md`](skills/citable/references/ai-crawlers.md).

## FAQ

**Does blocking GPTBot hurt my ChatGPT visibility?**
No. GPTBot is OpenAI's training crawler. ChatGPT search uses OAI-SearchBot, and live page fetches use ChatGPT-User. OpenAI documents them as independent controls.

**Will this work on WordPress, Webflow, Shopify, Framer?**
Yes. Point it at the live URL. These platforms render server-side, so the JS-shell gate rarely fires; robots.txt, schema and content rules are where they usually lose points.

**Why Python and not Node?**
One file, standard library only, runs anywhere Claude Code, a CI runner or a Mac already has Python. No `npm install`, no supply chain.

**Can I add an agent or a rule?**
Yes. See [CONTRIBUTING.md](CONTRIBUTING.md). Agents are one dict entry; rules are one entry in `RULES` plus a check in `run_rules`, with a fixture and a test.

## Contributing

Issues and PRs welcome, especially new AI agents as operators publish them, false positives with a reproducing HTML snippet, and fix recipes for more stacks. Run the tests with:

```bash
python -m unittest discover -s tests -v
```

## Author

Built by **[Athul Iyju Jacob](https://athuliyjujacob.com)**, marketing lead and independent researcher on brand visibility in AI-generated answers.

[Apache 2.0](LICENSE) © 2026 Athul Iyju Jacob

**Using citable in your own project?** If you share it or something built on it, keep the [NOTICE](https://github.com/aijacob/citable/blob/main/NOTICE) file with it, as the license asks. A visible credit is optional and always welcome:

```md
[![Made with citable](https://img.shields.io/badge/made_with-citable-f4f1ea)](https://github.com/aijacob/citable)
```
