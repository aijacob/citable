# citable rule canon

Every rule has a stable ID. The detector reports the ID; this file explains why it matters and how to fix it. Severity weights: critical 35, high 18, medium 9, low 4, info 0. Page-level rules scale with the share of pages affected (`weight x (0.35 + 0.65 x affected/evaluated)`), so one bad page costs less than a site-wide problem.

**Scoring.** Each category starts at 100 and loses points per finding. The overall score is the weighted mean: Crawler access 30%, Extractability 25%, Entity & trust 25%, Citability 20%. Grades: A 90+, B 80+, C 70+, D 60+, F below 60.

**Gates.** `ACC001`, `ACC002` and a critical `ACC004` cap the overall score at 49. A site AI engines cannot fetch or read cannot be cited, however good the rest is.

"Content pages" below means pages with 300+ words of text, or marked up as an article.

---

## Crawler access

### ACC001 AI search crawlers are blocked in robots.txt (critical, gate)
Search agents (OAI-SearchBot, Claude-SearchBot, PerplexityBot, Googlebot, Bingbot, Applebot and others) build the indexes AI answers retrieve from. User agents (ChatGPT-User, Claude-User, Perplexity-User) fetch a page live when someone asks about it. Blocking either removes the site from those answers. This usually happens by accident: a copied "block all AI" robots.txt snippet, or a CMS plugin, that lumps search agents in with training crawlers.

**Fix.** Remove the Disallow for those tokens, or give them an explicit group:
```
User-agent: OAI-SearchBot
User-agent: Claude-SearchBot
User-agent: PerplexityBot
Allow: /
```
citable implements RFC 9309: a crawler obeys only the group that names its token exactly, falling back to `*` when none does; the longest matching path wins and Allow wins ties.

### ACC002 robots.txt blocks every crawler (critical, gate)
`User-agent: *` with `Disallow: /` and no agent-specific groups. Common on staging sites that went live with the staging robots.txt.

### ACC003 AI training crawlers are blocked (info)
GPTBot, ClaudeBot, Google-Extended, Applebot-Extended, CCBot, Meta-ExternalAgent, Bytespider, Amazonbot, MistralAI-Training. Blocking these stops future content being used for model training. It does not remove the site from AI search answers as long as search and user agents stay allowed. Google-Extended in particular does not affect Google Search or AI Overviews. Report it, never score it, never push the owner either way.

### ACC004 Page is an empty JavaScript shell (critical, gate on the homepage or most pages)
Fires when a page has under 60 words of text in the raw HTML and either an app root (`#root`, `#app`, `#__next`, `#__nuxt`) or 3+ scripts. Most AI crawlers fetch HTML and do not execute JavaScript, so a client-rendered single-page app looks blank to them. Downgraded to high when only a minority of pages are affected and the homepage is fine.

**Fix.** Server-side rendering or static generation (Next.js, Nuxt, Astro, SvelteKit, Remix), or a prerender service for legacy SPAs. Verify by running citable against the built folder or with `curl -A "OAI-SearchBot" URL | grep "<your headline>"`.

### ACC005 Page forbids indexing or snippet reuse (high, critical on the homepage)
`noindex`, `none`, `nosnippet` or `max-snippet:0` in a robots meta tag or the `X-Robots-Tag` header. Snippet controls are honoured by AI features: Google applies `nosnippet` to AI Overviews. Usually left over from staging or set by an SEO plugin on a whole post type.

### ACC006 CDN or firewall treats AI crawlers differently (high)
Only with `--probe-bots`. citable requests the homepage once as a browser and once per AI agent, and flags agents that get 401/403/406/429/451/503, no response, or a challenge page while the browser gets a normal response. Managed bot protection on Cloudflare, Akamai, Fastly, Vercel and others can block AI agents by default.

**Caveat.** Real crawlers come from published IP ranges; citable's probe does not. Some edges block unverified requests that claim to be a bot, which is correct behaviour. So treat this as "investigate", then check the CDN's bot or AI crawler settings and its logs for the real agent.

### ACC007 No sitemap.xml (medium)
Sitemaps tell crawlers which canonical URLs exist and when they changed. Include `lastmod`, and keep it honest.

### ACC008 Sitemap not declared in robots.txt (low)
Add `Sitemap: https://example.com/sitemap.xml`. It is how crawlers that never see your search console find the sitemap.

### ACC009 No robots.txt (low)
Crawlers treat a missing robots.txt as allow-all, so this is not blocking. Publish one anyway to state policy and declare the sitemap. In URL mode, citable treats a robots.txt that returns an HTML page (a soft 404) as missing.

### ACC010 Page returned an error status (high)
4xx and 5xx URLs found in the sitemap or internal links. Fix, redirect, or remove them from the sitemap and links.

### ACC011 Missing canonical (low) / ACC012 Canonical on another host (medium)
Canonicals consolidate duplicate URLs. A canonical pointing at another domain tells engines to credit that domain instead. Legitimate only for syndicated content. When auditing a staging host, ACC012 will fire for every page; that is expected.

### ACC013 No llms.txt (low) / ACC014 malformed llms.txt (low)
`llms.txt` is a proposed convention (llmstxt.org): a markdown file at the root with an H1 name, a `>` summary, and lists of links to the pages that matter. Adoption by the major engines is limited and unconfirmed, so citable weights it low. It is cheap and also helps coding agents and docs tools. Draft one with `citable.py llms`.

---

## Extractability

### STR001 Not exactly one H1 (medium)
The H1 is the strongest statement of what a page is about. Zero H1s (often a logo or hero image used instead) or several (a theme that wraps every section title in H1) blur it.

### STR002 Heading levels skip (low)
H2 to H4 with no H3. Engines chunk pages by heading outline; a broken outline produces chunks with the wrong context.

### STR003 Answer is buried (high)
On content pages, the first substantial paragraph (12+ words) within the first 12 text blocks must exist and be 110 words or fewer. AI answers favour pages where the direct answer comes first, in a self-contained paragraph that still makes sense when lifted out on its own.

**Fix.** Lead with a 40 to 80 word paragraph that answers the page's main question outright, then give detail. Pattern: answer, key number or condition, one qualifier.

### STR004 Walls of text (medium)
Paragraphs over 150 words. Long paragraphs bury claims and split badly into retrieval chunks.

### STR005 No question-shaped headings (medium)
Content pages with 3+ H2/H3 headings and none phrased as a question. People prompt AI engines with questions; headings that mirror them make the matching passage easy to find. Not every heading needs to be a question: one or two per page is enough.

### STR006 Missing title (high) / STR007 Missing meta description (medium) / STR008 Duplicate titles (medium)
Titles and descriptions are the first summary an engine sees and often the text shown with a citation.

### STR009 Long page with no lists or tables (low)
600+ word content pages with fewer than 3 list items and no table. Steps, specs and comparisons are most extractable as lists and tables.

### STR010 Missing lang (low) / STR011 Images missing alt (low) / STR012 Content not in paragraph markup (low)
`lang` routes content to the right language market. Alt text is read by multimodal engines and gives text-only crawlers context (empty `alt=""` is fine for decorative images; only a missing attribute counts). STR012 fires when 150+ words of text sit in bare divs with no `<p>` at all.

---

## Entity & trust

### ENT001 No structured data (high) / ENT002 Invalid JSON-LD (high)
JSON-LD is the cheapest way to state facts unambiguously: who publishes this, what type of thing it is, when it changed. Invalid JSON is silently ignored, so ENT002 means the effort was wasted.

### ENT003 Homepage does not declare who you are (medium) / ENT004 No sameAs (low)
An Organization, LocalBusiness or Person entity on the homepage, with `sameAs` links to official profiles (LinkedIn, Wikipedia, Wikidata, Crunchbase, GitHub, Google Business Profile), lets engines connect the site to everything else known about the brand. Weak entity resolution is a common reason smaller brands are left out of answers.

### ENT005 Article schema missing author or dates (medium)
`author`, `datePublished`, `dateModified` on Article, BlogPosting, NewsArticle, TechArticle and similar types.

### ENT006 No visible author (medium) / ENT007 No dates (medium) / ENT008 Stale (low)
Visible bylines and dates are trust signals and freshness signals. citable detects authors from `rel=author`, `meta name=author`, `itemprop=author`, author or byline classes, or an author in JSON-LD; dates from `<time datetime>`, article meta tags and JSON-LD. Stale means the newest date is over 18 months old. Only update `dateModified` when the content really changed.

### ENT009 Missing Open Graph tags (low)
`og:title`, `og:description`, `og:image`. Several AI surfaces and every chat app link preview use them.

---

## Citability

### CON001 Brand not named in the homepage opening (medium)
The brand name (from `og:site_name`, Organization schema, or the title) does not appear in the first ~120 words of homepage headings and paragraphs. If the homepage never says the name in body copy, a model has nothing to attach the description to.

### CON002 Hype-heavy copy (medium)
4+ hype words per 1,000 words (and at least 3 in total): revolutionary, cutting-edge, world-class, seamless, unlock, elevate, best-in-class, innovative and similar. These words carry no checkable information, so engines skip them and quote whoever stated a fact. Replace each with the specific claim it stands in for.

### CON003 Few concrete facts (low)
Fewer than 3 concrete facts per 1,000 words on content pages: numbers with units, prices, percentages, years, counts. Specific, verifiable facts are what gets quoted.

### CON004 No outbound source citations (low)
500+ word content pages (not the homepage) with no links to other sites outside nav and footer, ignoring social profiles. Pages that cite primary sources read as more trustworthy and give engines corroboration.

### CON005 No plain definition (low)
The homepage opening has no sentence of the form "<Brand> is a ...", "We build ...", "helps ...". A one-sentence definition is the line most likely to be lifted verbatim when someone asks "what is <Brand>?".
