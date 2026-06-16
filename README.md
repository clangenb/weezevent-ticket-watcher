# weezwatcher

A small, alert-only watcher for [Weezevent](https://weezevent.com) ticket
availability. It polls a ticket widget's public JSON endpoint and pushes you a
notification the moment a watched (cheap) tier flips from sold-out to available,
so you can go buy it yourself.

**It never buys, reserves, or carts anything.** It only reads the same public
availability data the widget itself loads, and tells you to act. See
[Out of scope](#out-of-scope) below.

Preconfigured for the *Burning Mountain Festival 2026* widget; point it at any
Weezevent widget by changing `TARGET_URL`.

## How it works

1. Every ~`POLL_INTERVAL_SECONDS` (jittered ±15%, floored at 60s), GET
   `https://api.weezevent.com/ticket/widgets/<slug>` — the slug is taken from
   `TARGET_URL`.
2. Parse the ticket tiers (name, price, `quantity_available`).
3. For each tier matching `WATCH_TIERS`, compare against the last-seen state in
   `STATE_FILE`. On a transition **into** available (and on the first-ever
   sighting of a watched tier already available), send one notification. No
   spam while it stays available; it re-alerts if it sells out and reappears.

Discovery notes and the exact JSON shape are in
[`discovery/FINDINGS.md`](discovery/FINDINGS.md).

## Setup

Requires Python 3.12+.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"          # drop [dev] if you don't want test/lint tools
cp .env.example .env             # then edit .env
```

### Fill in `.env`

- `TARGET_URL` — the widget page URL (default points at Burning Mountain 2026).
- `WATCH_TIERS` — comma-separated, case-insensitive substrings. Default
  `super early bird,early bird,phase 1,phase 2` (the currently sold-out cheap
  tiers). See [Changing which tiers are watched](#changing-which-tiers-are-watched).
- `NOTIFY_BACKEND` — `telegram` (default) or `ntfy`.
- Backend credentials — see below.

### Telegram (default backend)

1. In Telegram, message [@BotFather](https://t.me/BotFather), send `/newbot`,
   follow the prompts, and copy the **bot token** it gives you →
   `TELEGRAM_BOT_TOKEN`.
2. Send any message to your new bot first (bots can't DM you until you do).
3. Get your **chat id**: open
   `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` in a browser and read
   `result[].message.chat.id` → `TELEGRAM_CHAT_ID`.

### ntfy (alternative backend, zero account)

Set `NOTIFY_BACKEND=ntfy`, pick a hard-to-guess `NTFY_TOPIC` (e.g.
`weez-bmf26-9f3k2`), and subscribe to that topic in the
[ntfy app](https://ntfy.sh/app) or at `https://ntfy.sh/<topic>`.

### Verify credentials

```bash
weezwatcher --test-notify     # sends a test message and exits
```

## Running

### Locally

```bash
weezwatcher            # run the polling loop (Ctrl-C to stop)
weezwatcher --once     # single poll then exit (for cron / testing)
```

Logs are structured JSON lines on stdout.

### Docker

```bash
cp .env.example .env   # fill it in
docker compose up -d   # builds, runs detached, restarts unless stopped
docker compose logs -f
```

State persists in `./state.json` (bind-mounted), so restarts don't re-alert.

### launchd (macOS — recommended for a Mac Mini)

`weezwatcher` is a long-running loop, so a `KeepAlive` launchd **agent** is
cleaner than cron. Edit
[`launchd/com.weezwatcher.agent.plist`](launchd/com.weezwatcher.agent.plist) and
replace the two `__REPO__` placeholders with this repo's absolute path (and
`__USER__`-derived paths if you moved it). Then:

```bash
cp launchd/com.weezwatcher.agent.plist ~/Library/LaunchAgents/
launchctl load   ~/Library/LaunchAgents/com.weezwatcher.agent.plist   # start + run at login
launchctl unload ~/Library/LaunchAgents/com.weezwatcher.agent.plist   # stop
```

Logs go to `weezwatcher.out.log` / `weezwatcher.err.log` in the repo.

Prefer cron with the one-shot mode instead? Add:

```cron
*/2 * * * * cd /abs/path/to/weezevent-ticket-watcher && .venv/bin/weezwatcher --once >> weezwatcher.out.log 2>&1
```

(The long-running loop is preferred — it keeps its own jitter and in-process
state; cron is the fallback.)

## Changing which tiers are watched

Edit `WATCH_TIERS` in `.env`. It is a comma-separated list of case-insensitive
substrings; a tier alerts if its name contains any entry. Examples for this
event (tier names are prefixed `Resale - `):

- `super early bird` — only the single cheapest tier.
- `early bird,phase 1` — matches *Super Early Bird*, *Early Bird*, and *Phase 1*.
- `parking` — watch the parking tickets instead.

Run `weezwatcher --once` and read the `poll_complete` / `no_watched_tiers_yet`
log line to see exactly which tier names matched.

## Development

```bash
ruff check . && ruff format --check .
mypy
pytest
```

Tests use a saved sample payload (`discovery/sample_widget_response.json`) as a
fixture and never hit the network.

## Out of scope

Alerting only. No auto-purchase, no cart automation, no reserving/holding, no
multiple-account or inventory-grabbing behaviour — that violates ticketing terms
of service. The widget payload also exposes a cart/`steps` endpoint; this tool
deliberately does not call it.
