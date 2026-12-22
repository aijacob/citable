# Fix recipes

Copy, fill with the site's real data, paste. Never ship a placeholder value, and never mark up anything that is not visible on the page.

## robots.txt

### Allow AI answers, block training (the most common intent)
```
User-agent: *
Disallow: /admin/
Disallow: /cart/

# AI training crawlers: opted out
User-agent: GPTBot
User-agent: ClaudeBot
User-agent: Google-Extended
User-agent: Applebot-Extended
User-agent: Meta-ExternalAgent
User-agent: CCBot
User-agent: Bytespider
User-agent: Amazonbot
User-agent: MistralAI-Training
Disallow: /

Sitemap: https://example.com/sitemap.xml
```
Search and user agents (OAI-SearchBot, Claude-SearchBot, PerplexityBot, ChatGPT-User, Claude-User and the rest) fall through to the `*` group and stay allowed.

### Allow everything
```
User-agent: *
Disallow: /admin/

Sitemap: https://example.com/sitemap.xml
```

### Common mistake to remove
```
# This blocks AI search and citations, not just training:
User-agent: OAI-SearchBot
User-agent: PerplexityBot
User-agent: Claude-SearchBot
Disallow: /
```

### Remember the group rule
A crawler obeys only the most specific group naming it. If you add a `User-agent: PerplexityBot` group for some other reason, it no longer inherits your `*` rules, so repeat the Disallow lines you still need inside it.

## JSON-LD

Put each block in `<script type="application/ld+json">` in the `<head>`. One `@graph` per page keeps it tidy.

### Homepage: Organization + WebSite
```json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://example.com/#org",
      "name": "Example Co",
      "url": "https://example.com/",
      "logo": "https://example.com/logo.png",
      "description": "Example Co is a <category> that <does what> for <whom>.",
      "foundingDate": "2019",
      "address": { "@type": "PostalAddress", "addressLocality": "Dubai", "addressCountry": "AE" },
      "contactPoint": { "@type": "ContactPoint", "contactType": "sales", "email": "hello@example.com" },
      "sameAs": [
        "https://www.linkedin.com/company/example-co",
        "https://www.wikidata.org/wiki/Q123",
        "https://github.com/example-co"
      ]
    },
    { "@type": "WebSite", "@id": "https://example.com/#website", "name": "Example Co", "url": "https://example.com/",
      "publisher": { "@id": "https://example.com/#org" } }
  ]
}
```
Swap `Organization` for `LocalBusiness` (or a subtype like `Restaurant`, `EducationalOrganization`) when there is a physical location customers visit, and add `openingHoursSpecification` and `geo`.

### Personal site: Person
```json
{
  "@context": "https://schema.org",
  "@type": "Person",
  "@id": "https://example.com/#person",
  "name": "Full Name",
  "url": "https://example.com/",
  "jobTitle": "Role",
  "worksFor": { "@type": "Organization", "name": "Employer" },
  "knowsAbout": ["Topic one", "Topic two"],
  "sameAs": ["https://www.linkedin.com/in/handle", "https://github.com/handle"]
}
```

### Blog post or guide: BlogPosting / Article / TechArticle
```json
{
  "@context": "https://schema.org",
  "@type": "BlogPosting",
  "headline": "Exact H1 text",
  "description": "Same as the meta description",
  "author": { "@type": "Person", "name": "Author Name", "url": "https://example.com/team/author/" },
  "publisher": { "@id": "https://example.com/#org" },
  "datePublished": "2026-03-10",
  "dateModified": "2026-11-20",
  "mainEntityOfPage": "https://example.com/blog/post/",
  "image": "https://example.com/blog/post/cover.png"
}
```

### Product
```json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Product Name",
  "description": "What it is and who it is for, in one sentence.",
  "brand": { "@type": "Brand", "name": "Example Co" },
  "sku": "SKU-123",
  "offers": { "@type": "Offer", "price": "499.00", "priceCurrency": "AED", "availability": "https://schema.org/InStock",
              "url": "https://example.com/products/name/" }
}
```
Add `aggregateRating` only from real, verifiable reviews shown on the page.

### FAQ
Only when the questions and answers are visible on the page. Google limits FAQ rich results to a few site types, but the markup still states question and answer pairs unambiguously for other engines.
```json
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    { "@type": "Question", "name": "Visible question text?",
      "acceptedAnswer": { "@type": "Answer", "text": "Visible answer text." } }
  ]
}
```

## Meta tags
```html
<html lang="en">
<title>Specific page topic | Brand</title>
<meta name="description" content="120 to 160 characters stating what the page answers.">
<link rel="canonical" href="https://example.com/this-page/">
<meta property="og:site_name" content="Brand">
<meta property="og:title" content="Specific page topic">
<meta property="og:description" content="One-sentence summary.">
<meta property="og:image" content="https://example.com/og/this-page.png">
<meta property="og:type" content="article">
```
Remove `noindex`, `nosnippet` and `max-snippet:0` from pages you want quoted. To hide one block from snippets while keeping the page quotable, use `data-nosnippet` on that element instead.

## Visible byline and date
```html
<p class="byline">By <a rel="author" href="/team/author/">Author Name</a>,
  updated <time datetime="2026-11-20">20 November 2026</time></p>
```

## Answer-first rewrite

Pattern: **answer** in the first sentence, **the key number or condition** in the second, **one qualifier** in the third. 40 to 80 words. It must still make sense when lifted out with nothing around it.

Before:
> Choosing the right inverter can feel overwhelming. With so many options on the market, it's important to understand your needs. In this guide, we'll walk you through everything you need to know.

After:
> Size a string inverter at 80 to 100 percent of your panel array's capacity. For a 10 kW array in Dubai that means an 8 to 10 kW inverter, because summer heat cuts panel output by 10 to 15 percent. Choose microinverters instead if parts of the roof are shaded at different times of day.

## Hype to fact

| Hype | Ask | Replace with |
|---|---|---|
| world-class support | How fast, how available? | Replies within 2 hours, 7 days a week |
| cutting-edge technology | Which technology, doing what? | Runs on-device, no data leaves the phone |
| seamless onboarding | How long, how many steps? | Set up in 10 minutes with 3 steps |
| trusted by leading brands | Which ones, how many? | Used by 140 SMEs, including two regional banks (named, with permission) |
| revolutionary results | Measured how? | Cut reporting time from 6 hours to 40 minutes |

## Definition sentence (homepage)
`<Brand> is a <category> that <does what> for <whom>, <based where or differentiator>.`

Example: "Northwind Solar is a residential solar installer that designs, installs and maintains rooftop systems for villas in Dubai."

## Server rendering for JS shells
- **React SPA (Vite/CRA):** move to Next.js or Remix, or prerender routes at build with a static prerender step. For marketing pages, Astro with React islands is the lightest path.
- **Vue SPA:** Nuxt with `ssr: true` or `nuxi generate`.
- **Angular:** Angular SSR or prerendering.
- **Webflow, Framer, WordPress, Shopify:** already server-rendered; if citable flags ACC004 there, look for a client-side page builder widget or a "loading" overlay that hides content in the HTML.

Verify: run citable against the build output, or `curl -sA "OAI-SearchBot" https://example.com/ | grep -c "<p"`.
