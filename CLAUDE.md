# CLAUDE.md

Developer/agent orientation for **weezwatcher**, an alert-only watcher for
Weezevent ticket availability. End-user setup and run instructions live in
`README.md`; this file is the working context for changing the code.

## Hard constraint

Alerting only. The tool reads public availability data and notifies — it must
**never** purchase, reserve, cart, or call the Weezevent cart/`steps` endpoint.
Keep every new feature read-only.

## What it does

Polls a Weezevent ticket widget's public JSON endpoint on a loop, detects when a
watched (typically cheap) tier transitions sold-out → available, and pushes a
Telegram/ntfy notification. Optional extras: sold-out-again alerts and a periodic
availability digest.

## Architecture (data flow)

`__main__` (CLI) → `config.load_config()` → `watcher.run_loop()`, which each
cycle runs `client.fetch_payload()` → `parser.parse_tiers()` → match against
`WATCH_TIERS` → `state` transition detection → `notify` backend.

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven `Config`. Derives the API poll URL from `TARGET_URL`'s slug; floors the interval at 60s; parses the optional flags. |
| `client.py` | `fetch_payload()` — httpx GET with a realistic User-Agent + Referer + `Accept-Language: en-us`. |
| `parser.py` | `parse_tiers()` → `list[Tier]`. Finds the rates container *by structure* (the dict holding `rates_with_group`), not a hardcoded key; returns `[]` on shape changes rather than raising. |
| `models.py` | `Tier` dataclass. `available = quantity_available > 0` (there is **no** boolean sold-out field). `matches()` does case-insensitive substring matching for the watch list. |
| `state.py` | JSON state (`tier name → last-seen available bool`). `newly_available` / `newly_unavailable` / `merge_state`. Atomic write (temp file + replace). |
| `notify.py` | `Notifier` protocol + `TelegramNotifier`, `NtfyNotifier`, and `build_notifier()`. |
| `watcher.py` | `poll_once`, `run_loop`, `fetch_tiers`, alert/digest formatting, `summarize_tiers`, interval jitter. |
| `logging_setup.py` | Structured JSON-lines logging to stdout. |
| `__main__.py` | CLI: loop (default), `--once`, `--status`, `--test-notify`. |

## Notification semantics (the subtle part)

- **Available alert** fires when a watched tier is available now and its prior
  state is not `True` — covers both the first-ever sighting and a
  sold-out → available transition. It stays `True` afterward, so it does not
  re-alert until the tier sells out and reappears.
- **Sold-out-again alert** fires only when the prior state is `True` and the tier
  is now unavailable. Gated by `NOTIFY_ON_UNAVAILABLE` (default off); watched
  tiers only.
- **Send failure**: a tier whose notification fails is *not* persisted, so the
  next cycle re-detects the transition and retries.
- Only watched tiers are tracked in state; a watched tier absent from a poll
  keeps its previous value (not treated as a sell-out).

## Domain facts

- Endpoint: `GET https://api.weezevent.com/ticket/widgets/<slug>` — keyless,
  GET-only, no auth. `<slug>` is the last path segment of the widget URL.
- Rates live at `first_step.data["ticket-market-rates"].rates_with_group[].rates[]`
  with `name`, `price`/`min_price`, `currency`, `quantity_available`.
- The target event is a *resale market* (`on_resale`), so availability flickers
  as people list and buy — expect tiers to flip back and forth.
- Full discovery write-up: `discovery/FINDINGS.md`.

## Dev workflow

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/mypy
.venv/bin/pytest
```

Requires Python 3.12+. Quality bar: typed and **mypy --strict** clean, ruff
clean, tests passing.

## Conventions & gotchas

- Tests use the saved `discovery/sample_widget_response.json` fixture and never
  hit the network — keep new tests offline too.
- That fixture's session token is **scrubbed** to a placeholder; never commit a
  real token. `.env` (bot token, chat id) and `state.json` are git-ignored.
- Good-citizen polling: ±15% jitter, never below 60s, realistic headers.
- Keep it small — a personal utility, not a framework. Match the existing style;
  make surgical changes.

## Deployment

Primary target is a headless Mac Mini via a launchd **LaunchDaemon** (runs as a
non-root user, survives reboot, independent of GUI login). Docker (compose) is
the alternative. Install / stop / resume / uninstall commands are in `README.md`.
