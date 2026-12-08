# Answer-share probe

A repeatable way to measure whether AI engines mention and cite a brand today, so you have a baseline before fixes and a number to compare against after.

This is a field measurement, not a lab one. AI answers vary by engine, model version, location, phrasing, account history and day. Report results as a baseline with its sample size, never as a precise market share.

## 1. Build the query set (12 to 30 queries)

Write the questions a real buyer types, not branded queries. Mix these intents, roughly evenly:

| Intent | Pattern | Example (residential solar, Dubai) |
|---|---|---|
| Category | best <category> in <place/for audience> | best solar installers in Dubai |
| Problem | how do I <solve problem> | how do I cut my DEWA bill in summer |
| Comparison | <brand> vs <competitor>, <option A> vs <option B> | string inverter vs microinverter for a villa |
| Cost | how much does <thing> cost | how much does a 10 kW solar system cost in Dubai |
| Evaluation | is <thing> worth it, what to look for in <category> | is rooftop solar worth it in the UAE |
| Branded check | what is <brand>, is <brand> legit | what is Northwind Solar |

Keep the branded checks separate in the results. They test entity understanding, not visibility.

## 2. Run it

Preferred, when the session has a web search tool: run each query and read the top sources the search returns. This approximates retrieval for search-grounded engines but is not identical to any one assistant.

Best fidelity: hand the query set to the user as a checklist to paste into ChatGPT (search on), Perplexity, Gemini and Google (AI Overview), logged out or in a fresh session, from the target market's location.

## 3. Record

One row per query per engine:

```csv
query,intent,engine,date,brand_mentioned,brand_cited,position,cited_url,competitors_mentioned,notes
best solar installers in Dubai,category,perplexity,2026-12-08,yes,no,3,,"SunCo; BrightRoof",listed from a directory page
```

- `brand_mentioned`: the brand name appears in the answer text.
- `brand_cited`: a link to the brand's own domain appears as a source.
- `position`: order of first mention among brands named (blank if absent).
- `cited_url`: which page was cited. This shows which pages carry the brand.
- `competitors_mentioned`: who got the slot instead.

## 4. Report

- **Answer share** = queries where the brand is mentioned / non-branded queries run, per engine.
- **Citation share** = queries where the brand's domain is cited / non-branded queries run.
- **Competitor share** for the top 3 names that appear.
- **Source map**: which third-party pages (directories, review sites, Reddit, news) the engines cite for the category. These are where the brand needs to be present too.
- **Entity check**: does each engine describe the brand correctly on the branded queries? Any wrong fact is a fix item (schema, About page, sameAs, third-party profiles).

Pair each gap with a fix. If competitors are cited from comparison pages and the brand has none, the fix is a comparison page. If engines cite a directory listing, the fix is to claim and complete that listing.

## 5. Re-run

Same query set, same engines, 4 to 8 weeks after fixes ship, since crawlers and indexes need time to refresh. Compare per engine. Change the query set only by adding queries, so the original set stays comparable.
