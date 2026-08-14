# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

A Discord weather notifier. It sends a daily weather message (weather, temp, hourly precipitation
probability) to a Discord webhook for a fixed location, plus any temporary locations (e.g. travel
destinations) whose date range includes today. Temporary locations can also be managed live via
Discord slash commands (`/travel add|remove|list`, `/weather`, `/help`). No API keys are needed —
weather and geocoding both come from the free Open-Meteo API.

## Architecture: two independent runtimes sharing one `app/` codebase

This is the single most important thing to understand before editing anything — the same `app/`
directory is deployed three different ways, and each entrypoint pulls in only part of the module set.

**1. Batch notifier (`app/main.py`)** — runs as a long-lived container (`docker compose up -d`,
built from the root `Dockerfile`). An APScheduler `BlockingScheduler` fires once a day at
`config.yaml`'s `notify.hour/minute` (JST). Flow: `config_loader` → `weather_service.resolve_today_locations`
→ `weather_service.build_weather_message` → `notifier.send_discord_notification` (webhook, with
exponential-backoff retry). `RUN_ONCE=true` runs the job once and exits, for manual testing.

**2. Discord slash commands, split into two Cloud Run services** (built from the same `Dockerfile.web`
image, differentiated only by the `APP_MODULE` env var) — this split exists solely to work around
Discord's 3-second interaction response timeout:
- **Service A** (`interactions_server.py`, `APP_MODULE=interactions_server:app`): public, no IAM auth.
  Verifies the Ed25519 request signature (`discord_verify.py`) and that the caller's Discord user ID
  matches `DISCORD_OWNER_ID`, then immediately enqueues the command to Cloud Tasks (`tasks_client.py`)
  and returns a deferred-response ack. Does no real work itself.
- **Service B** (`task_worker.py`, `APP_MODULE=task_worker:app`): `--no-allow-unauthenticated`,
  callable only by Cloud Tasks via an OIDC token (`CLOUD_TASKS_INVOKER_SA`). Runs the actual command
  logic (`commands.py`: geocoding, weather fetch, GCS read/write) and PATCHes the original Discord
  message with the result (`discord_client.edit_original_response`).

Temporary-location state lives in GCS as a single JSON blob (`storage.py`, bucket = `GCS_BUCKET_NAME`),
read/written by Service B and read by the batch notifier. Because it's single-owner/low-frequency,
writes are whole-file overwrites with no locking. When `GCS_BUCKET_NAME` is unset, both the batch
notifier and (implicitly) local dev fall back to `config.yaml`'s `temporary_locations:` list.

`weather_service.py` is the shared glue between runtime 1 and runtime 2 (`resolve_today_locations`,
`build_weather_message`) — both `main.py` and `commands.py` call into it so location-resolution and
message-formatting logic isn't duplicated.

## Adding or changing a slash command

A new/changed command touches four places, in this order:
1. `scripts/register_slash_commands.py` — add the command/option definition to `COMMANDS`, then run it
   once locally against Discord's API (`DISCORD_BOT_TOKEN`, `DISCORD_APPLICATION_ID`, `DISCORD_GUILD_ID`
   env vars) to register it. This step is never deployed — it's a one-shot registration call.
2. `interactions_server.py`'s `_parse_command` only needs changes if the option shape is novel
   (it already generically handles top-level options and one level of subcommand nesting).
3. `commands.dispatch()` — add the `command == "..."` branch and its handler function.
4. Redeploy both Cloud Run services (they share the same image) since `commands.py` runs in Service B.

## Deployment

No CI/CD is wired up — deploys are manual `gcloud` commands. Two separate images:
- Root `Dockerfile` → batch notifier, run via `docker compose up -d --build` (self-hosted, not Cloud Run).
- `Dockerfile.web` → shared image for both Cloud Run services, entrypoint chosen by `APP_MODULE`
  (`gunicorn --bind :$PORT ... $APP_MODULE`).

To ship a change to the slash-command services:
```bash
docker build -f Dockerfile.web -t <artifact-registry-image>:latest .
docker push <artifact-registry-image>:latest
gcloud run services update weather-interactions-worker --region asia-northeast1 --image <image>:latest
gcloud run services update weather-interactions --region asia-northeast1 --image <image>:latest
```
Service A's runtime service account needs `roles/iam.serviceAccountUser` on `CLOUD_TASKS_INVOKER_SA`
to enqueue tasks — a 403 `iam.serviceAccounts.actAs` error from `interactions_server` logs means this
binding is missing. If a slash command silently times out with no logs at all reaching Service A, check
that Discord Developer Portal's "Interactions Endpoint URL" is actually set to `<Service A URL>/interactions`.

## Autonomous plan → build → evaluate cycle

`.claude/agents/` defines four project subagents (`planner`, `generator`, `performance-evaluator`,
`security-evaluator`) and `.claude/skills/dev-cycle/SKILL.md` orchestrates them into a loop driven by
a `SPEC.md` task list at the repo root: planner turns a feature prompt into README.md wording + SPEC.md
tasks (no implementation detail) → generator implements exactly one task per run → the two evaluators
actually run the code and review it for security, bouncing failures back to generator. None of the four
subagents are permitted to run deploy/push commands — that gate is intentionally left to the orchestrator,
which must get explicit user approval before deploying.

## Local dev

```bash
cp .env.example .env   # fill in DISCORD_WEBHOOK_URL at minimum
docker compose up -d --build
docker compose run --rm -e RUN_ONCE=true weather-notifier   # send one notification immediately
docker compose logs -f
```
`config.yaml` is bind-mounted read-only into the batch container, so edits apply without a rebuild
(but do require a restart to be picked up, since it's only read at scheduler startup / per RUN_ONCE run).

`pytest` unit tests live under `tests/`, covering `config_loader`, `weather_client`, `geocoding`,
`notifier`, `discord_verify`, `weather_service`, and `commands` — all external HTTP/GCS calls are
mocked via `monkeypatch`. Run with `pip install -r requirements-dev.txt && pytest` (pytest config
is in `pyproject.toml`, which adds `app/` to `pythonpath` so tests import modules the same flat way
`app/` code does). CI (`.github/workflows/test.yml`) runs this on every push/PR to `master`. The
Flask HTTP layer (`interactions_server.py`, `task_worker.py`) and GCP client wiring
(`storage.py`, `tasks_client.py`, `discord_client.py`) are not covered — only pure/mockable logic
is. There is no lint config in this repo.

## Conventions

- All source lives flat under `app/` (no subpackages) and imports each other as top-level modules
  (e.g. `from config_loader import load_config`), not via relative/package imports — this matches how
  `Dockerfile`/`Dockerfile.web` `COPY app/ ./` flattens things into `/app`.
- Each external integration gets its own `*Error` exception class (`WeatherFetchError`, `GeocodingError`,
  `StorageError`, `TaskEnqueueError`, `NotifyError`, `DiscordAPIError`) and callers catch it to degrade
  gracefully rather than crash — e.g. one location's weather-fetch failure doesn't block the others,
  GCS read failure falls back to `config.yaml`.
- Docstrings and comments are in Japanese, matching the rest of the codebase.
- Date/"today" logic is always pinned to JST explicitly (`ZoneInfo("Asia/Tokyo")` in `config_loader.py`)
  rather than relying on container TZ, because `Dockerfile.web` (Cloud Run services) does not set
  `TZ=Asia/Tokyo` the way the root `Dockerfile` does.
