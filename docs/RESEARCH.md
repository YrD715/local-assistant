# Web research

Free, optional web access; local inference stays local. Default provider adapter DDGS, configurable SearXNG adapter, manual URL and ordinary browser fallback. Public search endpoints may throttle, fail or disable JSON; no availability guarantee, paid API or required account. Provider selection is independent of the model.

| Mode | Queries | Pages | Link depth |
|---|---:|---:|---:|
| Offline | 0 | 0 | 0 |
| Quick | 1 | 3 | 0 |
| Standard | 3 | 8 | 2 |
| Deep | 8 | 25 | 4 |

These are adjustable maximums, not targets. Automatic mode checks local knowledge first and uses standard/quick as appropriate; always-research verifies relevant facts online. Enforce total elapsed time, bytes, token and link budgets, cancellation and cache TTLs in addition to counts.

Pipeline: derive privacy-safe query from application/version/question; search; deduplicate/rank official versioned sources; fetch real pages; extract readable text and links; rank and follow relevant links within budget; compare evidence; select compact excerpts with source IDs; generate answer; render clickable citations; cache allowed findings and timestamps. Follow links only through safe fetch policy, avoid loops, same-domain overfetch and irrelevant pages. Do not treat snippets as full-page evidence. For conflicting docs, report version differences and uncertainty.

Prefer official version-specific docs, vendor sites, official repos/releases, reputable guides, community forums, then general results. Record actual URL/title/version/retrieval time, redirects and content hash; stale cached evidence is visibly labeled. No fabricated sources or model-directed downloads.

Candidate dependencies (verify Python 3.13 and license in phase 1): HTTPX, Beautiful Soup, Trafilatura, pypdf; optional Playwright for JS-heavy pages with explicit user installation, sandboxed and network-restricted. No logins, paywall/CAPTCHA bypass or cookies from user's browser. Respect robots/terms and reasonable rate limits; fail gracefully. See SECURITY.md for SSRF, privacy and untrusted-content controls.
