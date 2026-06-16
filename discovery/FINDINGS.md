# Discovery findings — Weezevent ticket widget

## Target

- Widget page: `https://widget.weezevent.com/ticket/burning-mountain-festival-2026?locale=en-us`
- The page is a Vite/React SPA shell (~1.2 KB HTML). Ticket data is loaded
  client-side from a JSON endpoint; the HTML embeds `window.weezConfig` with
  `"url":{"api":"https://api.weezevent.com"}`.

## The data endpoint

```
GET https://api.weezevent.com/ticket/widgets/{slug}
```

For this event, `{slug}` = `burning-mountain-festival-2026` (the last path
segment of the widget URL):

```
GET https://api.weezevent.com/ticket/widgets/burning-mountain-festival-2026
```

- **Method:** GET only (response `Allow: GET, HEAD, OPTIONS`).
- **Auth:** none. No API key, no cookies (`Set-Cookie` absent), no CSRF/Bearer
  token. Returns HTTP 200 with even a default User-Agent and zero custom
  headers. This is the keyless *internal* widget API, distinct from Weezevent's
  official partner API (`docapi.weezevent.com`), which does require a signed
  per-partner key — we are **not** using that one.
- **Headers we send anyway (etiquette / stability):**
  - `User-Agent`: a realistic browser UA.
  - `Accept-Language: en-us` — the response `Vary: origin, Accept-Language`, so
    this keeps tier labels in English.
  - `Referer`: the widget page URL (mirrors what the browser does).
- **The `first_step.token` JWT in the body** is for advancing the cart/resale
  step (`POST /ticket/widgets/{slug}/steps/{slug}`). We never call that — it is
  the purchase/hold flow and is explicitly out of scope.

## JSON paths

Rates live at:

```
first_step.data["ticket-market-rates"].rates_with_group[].rates[]
```

The `data` sub-key (`ticket-market-rates`) is the resale-step container; other
widget step types may use a different key, so the parser locates the container
by looking for the dict that holds `rates_with_group` rather than hardcoding the
key. Per-rate fields (confirmed against live data):

| Field | JSON path (per rate) | Notes |
|-------|----------------------|-------|
| (a) tier name | `.name` | e.g. `"Resale - Phase 1"` |
| group | `.group_name` | e.g. `"Festival Ticket (Camping in your own tent included)"` |
| (b) price | `.price` (fallback `.min_price`) | float; `.currency` e.g. `"CHF"` |
| (c) availability | `.quantity_available` | integer; `0` = sold out, `>0` = N left. **No boolean sold-out field** — derive `available = quantity_available > 0`. |

Event-level context: `...["ticket-market-rates"].event.currency`,
`.event.min_price`, `.event.on_resale`, and `.soldout_label` (`"Unavailable"`).

## Live snapshot at discovery time

Event `on_resale = true`, currency CHF, `min_price` 21.33. Festival Ticket group
(prices rise per phase, so the cheap tiers are the sold-out ones):

| Tier | Price (CHF) | quantity_available |
|------|-------------|--------------------|
| Resale - Super Early Bird | 163.90 | 0 (sold out) |
| Resale - Early Bird | 204.92 | 0 (sold out) |
| Resale - Phase 1 | 235.69 | 0 (sold out) |
| Resale - Phase 2 | 266.46 | 0 (sold out) |
| Resale - Phase 3 | 297.23 | 21 |
| Resale - Phase 4 | 328.00 | 26 |

A full captured response is saved at
[`sample_widget_response.json`](sample_widget_response.json) and is used as the
unit-test fixture.

## Rate-limiting / etiquette

No rate-limit headers (`X-RateLimit-*`, `Retry-After`) or anti-bot challenge
observed; served by uWSGI. Polling ~every 2 minutes (~720/day) for personal use
is low volume. We still: jitter the interval ±15%, never poll below 60s, send a
realistic UA + `Accept-Language`, and back off on non-200/5xx. Read-only — the
cart/`steps` endpoint is never touched.

## Strategy decision — Route A (no browser)

**Chosen: Route A.** The endpoint is reachable with static, replayable headers
and no per-session token, so the watcher polls it directly with `httpx`. No
Playwright/Chromium at runtime or for discovery (discovery was done with plain
HTTP).

Route B (headless browser reading the rendered DOM) was the planned fallback for
the case where data is gated behind per-session tokens. It is **not needed** and
not implemented; if the endpoint ever locks down, reintroduce a Playwright-based
fetcher behind the same `parse_tiers` interface.
