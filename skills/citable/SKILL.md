---
name: citable
description: Audit and fix a website so AI answer engines (ChatGPT search, Perplexity, Claude, Gemini, Google AI Overviews, Microsoft Copilot) can crawl, understand and cite it. Use for GEO, AEO, LLM SEO or AI search visibility, "why doesn't ChatGPT mention us", llms.txt, AI crawlers in robots.txt, schema for AI, or checking a URL, built site folder or repo before launch.
license: Apache-2.0
metadata:
  author: Athul Iyju Jacob
  version: 1.0.2
  homepage: https://github.com/aijacob/citable
---

# citable

Make a site the source AI answers quote. citable pairs a zero-dependency detector (`scripts/citable.py`) with a judgment pass only a model can do, then writes the fixes.

The detector answers the mechanical questions: can each AI agent fetch the page, does the HTML contain the content without JavaScript, is there structured data, is the answer near the top, are there facts worth citing. You answer the rest: is the answer actually good, is the entity unambiguous, would a model trust and quote this page over a competitor's.

## Modes

Pick the mode from the request. Default to **audit**.

| Mode | When | Writes code? |
|---|---|---|
| audit | "check", "audit", "why aren't we cited", a URL or folder with no instruction | No |
| fix | "fix it", "make it citable", working inside the site's repo | Yes, source files only |
| probe | "are we showing up in ChatGPT", "answer share", "who gets cited instead" | No |
| ci | "add this to CI", "fail the build", "GitHub Action" | Workflow file only |

## Step 1: Run the detector

Find the target. In order of preference:
1. A built output folder in the repo (`dist/`, `out/`, `build/`, `public/`, `_site/`, `.output/public/`). Build first if the project has a build script and no output exists. Built HTML is what crawlers see; source templates are not.
2. A live URL the user gave.
3. A single HTML file.

```bash
# Python 3.10+, no installs. On Windows use `py` instead of `python3`.
python3 scripts/citable.py audit <url-or-folder> --format json --out citable.json
python3 scripts/citable.py audit <url-or-folder>                       # human-readable
python3 scripts/citable.py audit ./dist --base-url https://example.com # folder with its public origin
python3 scripts/citable.py audit https://example.com --probe-bots      # also test CDN/WAF bot blocking
```

Resolve `scripts/` relative to this SKILL.md. Read the JSON; it holds the score, category scores, the per-agent crawler matrix and every finding with its affected pages.

If the shell cannot reach the site (sandboxed network), say so in one line and ask for a built folder or saved HTML instead. Do not invent results.

## Step 2: Triage

Gates come first. If any of these fired, lead the report with them, because nothing else matters until they are fixed:
- `ACC001` AI search or user agents blocked in robots.txt
- `ACC002` whole site disallowed
- `ACC004` pages are empty JavaScript shells to crawlers
- `ACC005` on the homepage (noindex or nosnippet)
- `ACC006` CDN or firewall blocking AI agents (verify before asserting, see references/rules.md)

Then order the rest by impact over effort. A medium finding on 40 pages usually beats a high finding on one page. `ACC003` (training bots blocked) is never a bug: present it as the owner's choice and do not recommend unblocking unless they ask.

Read `references/rules.md` for the reasoning behind any rule before explaining it.

## Step 3: Judgment pass

Read the homepage and the 3 to 5 most important content pages (product, pricing, top guides). For each, check what the detector cannot:

1. **The answer test.** Write the one question this page should be cited for. Does the first paragraph answer it in plain words, in under 80 words, without needing the rest of the page? If not, draft the paragraph.
2. **Entity clarity.** Could a model state, from this site alone, who the brand is, what category it is in, where it operates and who it serves? Is the name spelled the same everywhere (title, schema, copy, footer)?
3. **Quotability.** Find the three sentences a model is most likely to lift. Are they specific (numbers, names, conditions) or generic? Rewrite generic ones.
4. **Comparison gaps.** Buyers ask "X vs Y" and "best X for Z". If the site has no page that answers those honestly, list the pages to create.
5. **Trust signals.** Named authors with credentials, dated updates, cited sources, real contact details, reviews that are verifiable.

Keep claims grounded in what you read. Quote the site's own copy when you criticise it.

## Step 4 (probe mode, optional): Measure answer share

Only when the user wants to know whether AI engines mention them today. Follow `references/answer-share.md`: build a query set, run it through the web search tool you have (or hand the set to the user to run in ChatGPT, Perplexity and Gemini), and record mention, citation and competitor for each query. Report answer share and citation share as a baseline to re-run after fixes. Never present a handful of queries as a statistically solid measurement.

## Step 5: Deliver

**Audit report** (default). Keep it tight:

```
## Verdict
<score>/100 (<grade>). One or two sentences: the single biggest reason this site is or is not citable.

## Fix first
1. <gate or top issue>: what is wrong, where, the exact fix. Effort: S/M/L.
2. ...
(3 to 7 items, ranked)

## Page rewrites
<For each key page: the question it should answer, current opening, proposed opening.>

## Patches
<Ready-to-paste robots.txt, JSON-LD, llms.txt, meta tags. From references/fix-recipes.md, filled with the site's real data.>

## Re-check
<The exact command to re-run, and the score the fixes should reach.>
```

Write the report to `citable-report.md` in the project when working in a repo. Otherwise reply with it.

**Fix mode.** Apply changes to source templates and content, never to built output. Use `references/fix-recipes.md` for every patch. After editing, rebuild if needed, re-run the detector and report the before and after score. If a fix needs a decision the user has not made (unblocking a bot, changing hosting, rewriting positioning), do not make it; list it under "Needs your call".

**CI mode.** Add the GitHub Action from the repo README, pointed at the build output, with a `fail-under` set 5 points below the current score so it catches regressions without blocking today's build.

**llms.txt.** Draft one with `python3 scripts/citable.py llms <target> --base-url https://example.com`, then edit the summary line by hand so it states what the brand is in one sentence.

## Ground rules

- Never promise citations or rankings. citable removes the reasons an engine cannot or will not cite a page; it cannot force inclusion.
- Structured data must describe what is visible on the page. No FAQPage for questions that are not on the page, no Review or AggregateRating you cannot verify, no invented authors.
- Do not stuff keywords or write for bots. Every rewrite must read better for a human too.
- Treat `llms.txt` as low priority. Recommend it, do not oversell it.
- Spoofed-agent probes can trip bot protection by design. Report `ACC006` as "your edge treats AI agents differently, verify in the CDN dashboard", not as proof.
- Respect the owner's choices about training crawlers.
- Do not run the detector against sites the user does not own or have permission to test with `--probe-bots`.
