# weezwatcher

[![CI](https://github.com/clangenb/weezevent-ticket-watcher/actions/workflows/ci.yml/badge.svg)](https://github.com/clangenb/weezevent-ticket-watcher/actions/workflows/ci.yml)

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
weezwatcher --status   # print current availability of ALL tiers and exit
```

`--status` is a read-only query (no notification needed) that prints every tier
across all groups with its price and current availability. Logs from the loop
are structured JSON lines on stdout.

### Optional alerts

Two extra behaviours, both off by default, configured in `.env`:

- `NOTIFY_ON_UNAVAILABLE=true` — also alert when a watched tier goes from
  available back to sold out (pairs with the "available" alert so you know a
  window closed). Watched tiers only.
- `DIGEST_INTERVAL_HOURS=24` — push a periodic digest of *all* tiers'
  availability every N hours (`0` disables it). Fractional values allowed.

### Docker

```bash
cp .env.example .env   # fill it in
docker compose up -d   # builds, runs detached, restarts unless stopped
docker compose logs -f
```

State persists in the named volume `weezwatcher-state` (mounted at `/data`), so
restarts don't re-alert.

### launchd (macOS — recommended for a Mac Mini)

`weezwatcher` is a long-running loop, so launchd with `KeepAlive` is cleaner than
cron. Which launchd job depends on how the Mini is used:

**LaunchDaemon (recommended for a headless / always-on Mini).** Runs at boot,
independent of any GUI login, as a chosen non-root user — the right fit when no
one is logged into the desktop. The shipped
[`launchd/com.weezwatcher.daemon.plist`](launchd/com.weezwatcher.daemon.plist)
uses `__USER__` and `__REPO__` placeholders — replace them with the account that
owns the checkout and the repo's absolute path before installing. Install (needs
sudo):

```bash
sudo cp launchd/com.weezwatcher.daemon.plist /Library/LaunchDaemons/com.weezwatcher.plist
sudo chown root:wheel /Library/LaunchDaemons/com.weezwatcher.plist
sudo chmod 644        /Library/LaunchDaemons/com.weezwatcher.plist
sudo launchctl bootstrap system /Library/LaunchDaemons/com.weezwatcher.plist   # start now + at boot

sudo launchctl print     system/com.weezwatcher     # status
sudo launchctl kickstart -k system/com.weezwatcher  # restart after editing .env/code
sudo launchctl bootout   system/com.weezwatcher     # stop now (see "Stopping" to keep it off)
```

**Stopping the daemon.** `bootout` stops it immediately, but it returns on the
next reboot (launchd reloads `/Library/LaunchDaemons` at boot). To stop it *and*
keep it from restarting, while leaving it installed for easy resume:

```bash
sudo launchctl disable system/com.weezwatcher   # persist "off" across reboots
sudo launchctl bootout system/com.weezwatcher   # stop the running instance now
```

Resume later with `sudo launchctl enable system/com.weezwatcher && sudo launchctl
bootstrap system /Library/LaunchDaemons/com.weezwatcher.plist`. To uninstall
completely, run `bootout` and then
`sudo rm /Library/LaunchDaemons/com.weezwatcher.plist`.

**LaunchAgent (only if a user is logged into the desktop).** No sudo, but it
runs only while that user has an active GUI session, so it won't survive a
reboot on a headless box. Edit the two `__REPO__` placeholders in
[`launchd/com.weezwatcher.agent.plist`](launchd/com.weezwatcher.agent.plist),
then:

```bash
cp launchd/com.weezwatcher.agent.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.weezwatcher.agent.plist   # start
launchctl bootout   gui/$(id -u)/com.weezwatcher.agent                                # stop
```

Either way, logs go to `weezwatcher.out.log` / `weezwatcher.err.log` in the repo.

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
