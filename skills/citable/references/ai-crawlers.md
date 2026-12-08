# AI crawlers citable checks

Verified against operator documentation in December 2026. Operators rename and add agents; when one changes, update `AI_BOTS` in `scripts/citable.py` and this table together.

| Token | Operator | Purpose | What it powers |
|---|---|---|---|
| Googlebot | Google | search | Google Search, AI Overviews and AI Mode |
| Bingbot | Microsoft | search | Bing and Microsoft Copilot answers |
| OAI-SearchBot | OpenAI | search | ChatGPT search results and citations |
| ChatGPT-User | OpenAI | user | ChatGPT fetching a page a user asked about |
| Claude-SearchBot | Anthropic | search | Claude web search index |
| Claude-User | Anthropic | user | Claude fetching a page a user asked about |
| PerplexityBot | Perplexity | search | Perplexity answers and citations |
| Perplexity-User | Perplexity | user | Perplexity fetching a page a user asked about |
| Applebot | Apple | search | Siri, Spotlight and Apple Intelligence answers |
| Amazonbot | Amazon | search | Alexa and Rufus answers |
| DuckAssistBot | DuckDuckGo | search | DuckAssist answers |
| MistralAI-User | Mistral | user | Le Chat fetching a page a user asked about |
| Meta-ExternalFetcher | Meta | user | Meta AI fetching a link a user shared |
| GPTBot | OpenAI | training | OpenAI model training |
| ClaudeBot | Anthropic | training | Anthropic model training |
| Google-Extended | Google | training | Gemini training and grounding; does not affect Search or AI Overviews |
| Applebot-Extended | Apple | training | Apple model training |
| Meta-ExternalAgent | Meta | training | Meta model training |
| CCBot | Common Crawl | training | Open dataset used by many model builders |
| Bytespider | ByteDance | training | ByteDance model training |

## Purposes

- **search**: builds the index that answers are retrieved from and cited. Block it and you disappear from that engine's answers.
- **user**: fetches one page in real time because a person asked about it. Block it and the assistant cannot open your page even when a user pastes the link.
- **training**: collects data for training future models. Blocking it is a legitimate business choice and does not remove you from AI search answers.

## Notes worth knowing

- **Independent controls.** OpenAI and Anthropic both document separate tokens per purpose, so you can allow search and block training. OpenAI notes robots.txt changes for search take about 24 hours to apply.
- **User-initiated fetches.** OpenAI states robots.txt rules may not apply to ChatGPT-User because the visit is triggered by a person. Anthropic states its bots, including Claude-User, honour robots.txt. citable still reports a block on a user agent, because your intent and the operator's behaviour can diverge.
- **Ads crawlers.** OpenAI also runs OAI-AdsBot, which only visits landing pages submitted as ChatGPT ads. citable does not check it; it is irrelevant to organic citation.
- **Do not block by IP.** Anthropic advises against blocking its IP ranges because that also stops the crawler reading robots.txt. Use robots.txt for policy and your CDN's verified-bot settings for enforcement.
- **Verification.** OpenAI publishes IP ranges per agent (searchbot.json, gptbot.json, chatgpt-user.json). Most CDNs verify major AI agents for you. That is why citable's `--probe-bots` result is a lead to investigate, not proof.

## Sources

- OpenAI, Overview of OpenAI crawlers: https://developers.openai.com/api/docs/bots
- Anthropic, robots.txt controls for Claude's crawlers: https://support.claude.com/en/articles/8896518
- RFC 9309, Robots Exclusion Protocol: https://www.rfc-editor.org/rfc/rfc9309
