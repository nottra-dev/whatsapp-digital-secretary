# Gina — WhatsApp Digital Secretary

> **Official source repository** for Gina, the self-hosted WhatsApp digital secretary.
> This is an independent project: it is not a WhatsApp/Meta product and is not
> affiliated with WhatsApp or Meta.

[![CI](https://github.com/nottra-dev/whatsapp-digital-secretary/actions/workflows/ci.yml/badge.svg)](https://github.com/nottra-dev/whatsapp-digital-secretary/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/nottra-dev/whatsapp-digital-secretary?color=5eead4&label=release)](https://github.com/nottra-dev/whatsapp-digital-secretary/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-7dd3fc.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-3776ab.svg)](https://github.com/nottra-dev/whatsapp-digital-secretary/actions/workflows/ci.yml)

A self-hosted, private digital secretary for WhatsApp. It answers customers in your
business tone, knows your services and prices, collects leads and appointment
requests, and prepares Gmail/Calendar actions that **you approve** from a local
dashboard.

Built for **small businesses, professional practices, tradespeople and local
services** that receive WhatsApp enquiries: it replies immediately, prepares PDF
quotes, and sends nothing without your go-ahead. Public site:
<https://gina-secretary.vercel.app>.

> **English** · [Italiano](README.it.md)

![Gina private dashboard: leads, PDF quotes, the approval queue and per-customer conversations](docs/demo-dashboard.gif)

<sub>Recorded from the demo dashboard (`python3 demo.py`), 21 November 2026.</sub>

<details>
<summary>Quote email — preview</summary>

![Quote email with summary card, total and attached PDF](docs/email-preview.png)

![Email preventivo su mobile, 375 px](docs/email-preview-mobile.png)
</details>

## Project status

| | |
|---|---|
| **Version** | [v1.5.0](CHANGELOG.md) (`pyproject.toml`) — inbound multimodality, fallbacks, web reading |
| **CI on `main`** | [All checks passing](https://github.com/nottra-dev/whatsapp-digital-secretary/actions/workflows/ci.yml) (last verified 20 Nov 2026): unit tests, every Python self-test, email delivery tests, Apps Script bridge handlers, shell syntax |
| **Python** | 3.11, 3.12, 3.13 and 3.14, all covered by CI |
| **Platform** | Linux or WSL2 with systemd user services (no Docker required) |
| **License** | MIT |

## Why this project

Most WhatsApp bots are either generic chatbots or expensive SaaS products. This
project is different: it runs on your computer, uses your real business data, keeps
conversation memory per customer, and never sends an email or creates a calendar
event without an explicit approval.

It is built on top of [OpenClaw](https://openclaw.ai) and the WhatsApp Web client.
It is independent software, not a WhatsApp Business API product and not affiliated
with Meta or WhatsApp.

## Who it is for

- **Professional practices** — first contact, data collection and an appointment in the
  calendar, with the confirmation email sent only after approval.
- **Tradespeople and installers** — site-visit requests and quotes built from your own
  price list, with VAT and totals recalculated server-side.
- **Agencies and consultants** — repetitive questions about services, timelines and
  packages handled automatically, while commercial proposals stay your decision.
- **Shops and local services** — consistent hours, area and availability even when
  nobody can answer WhatsApp.

Gina is not a generic chatbot: it knows the business, remembers the customer and
prepares real documents. Every action that leaves the business goes through an
explicit approval.

## Documentation

| Document | What it covers |
|---|---|
| [`docs/QUICKSTART.md`](docs/QUICKSTART.md) | Plain-language quick start for non-technical users: first install to first reply in 15 minutes (Italian) |
| [`docs/LOW_SPEC.md`](docs/LOW_SPEC.md) | Light machines: measured RAM, `low_memory` profile, zram and swap, `scripts/lowmem_check.py` field check, no Docker (Italian) |
| [`docs/AUDIT.md`](docs/AUDIT.md) | Verified audit of features, security, WhatsApp and remaining test gaps (Italian) |
| [`AI_AGENT_PROMPT.md`](AI_AGENT_PROMPT.md) | Copy-paste prompt for an AI agent: installs, connects and verifies everything (Italian) |
| [`docs/WEBSITE.md`](docs/WEBSITE.md) | Public site: build, SEO audit, analytics, security headers, deploy |
| [`docs/deploy.md`](docs/deploy.md) | Deploy: Vercel site, always-on backend, domain plan and releases |
| [`docs/TESTING.md`](docs/TESTING.md) | Automated checks plus the manual WhatsApp/dashboard/Google checklist |
| [`docs/E2E.md`](docs/E2E.md) | End-to-end run with a second phone and test accounts |
| [`docs/DISASTER_RECOVERY.md`](docs/DISASTER_RECOVERY.md) | Encrypted backups, verified restore, quarterly drill |
| [`docs/GDPR.md`](docs/GDPR.md) | Roles, retention, data subject rights, breach steps |
| [`docs/MEMORY.md`](docs/MEMORY.md) | Per-customer memory: facts, search, encryption, erasure |
| [`docs/WEBHOOKS.md`](docs/WEBHOOKS.md) | Signed webhooks: timestamp, verification snippets (Python/Node) and the anti-replay window |
| [`docs/PLUGINS.md`](docs/PLUGINS.md) | Guard plugin hooks and how to test a plugin |
| [`docs/WSL.md`](docs/WSL.md) | Installing on Windows with WSL2, step by step, plus a status check |
| [`docs/ALWAYS_ON.md`](docs/ALWAYS_ON.md) | Keeping the secretary online 24/7 on free hardware |
| [`docs/REMOTE_ACCESS.md`](docs/REMOTE_ACCESS.md) | Tailscale + SSH tunnel, no public port |
| [`docs/WHATSAPP_BAN.md`](docs/WHATSAPP_BAN.md) | What to do if the number gets restricted |
| [`docs/PUBLISHING.md`](docs/PUBLISHING.md) | Release checklist and repository settings |
| [`docs/WALKTHROUGH.md`](docs/WALKTHROUGH.md) | 60-second demo storyboard and recording kit |
| [`SECURITY.md`](SECURITY.md) | Threat model, hardening, 2FA and sessions, audit chain |
| [`docs/SECURITY-MODEL.md`](docs/SECURITY-MODEL.md) | Each attack (indirect injection, admin impersonation, forced approval, bursts) with the control, the test and the residual risk |

## Features

- **Human-like first contact** — greets the customer by the WhatsApp contact name,
  introduces itself, and asks what they need before quoting a price.
- **Business knowledge** — services, prices, hours, city, portfolio, FAQs and tone
  live in one configuration file, not in the prompt source code.
- **Lead qualification** — detects quotes, calls, support requests and suspicious
  messages; scores leads; writes an audit trail.
- **Appointment requests** — collects date/time and attendees, then queues a
  Calendar request for approval.
- **Email follow-ups** — writes a plain-text email and applies a fully coloured,
  responsive HTML template server-side (violet/cyan on deep indigo, quote summary,
  buttons and footer). Preview it in the dashboard before approving; there are no
  remote images, web fonts or tracking pixels.
- **Quote close loop** — the customer accepts or declines from the registered
  WhatsApp number with `ACCETTO <number>` / `RIFIUTO <number>`; the dashboard shows
  the result, and the owner can record a phone acceptance manually.
- **Manual quotes from the dashboard** — *Nuovo preventivo* lets the owner create a
  branded PDF without the bot, the AI provider or WhatsApp: items, discount, VAT,
  validity and notes, totals recalculated server-side, then the usual approval step.
  Duplicate an old quote in one click when a customer asks for an updated version.
- **Quote lifecycle** — expiry date with a “scaduto” badge, search, per-quote email
  preview, resend by duplication, and a CSV export for Excel or your accountant.
- **PDF quotes** — builds a branded A4 quote (items, quantity, unit price, discount,
  VAT and totals recalculated server-side), keeps it downloadable from the dashboard,
  and attaches it to the approval email. The email also shows a summary card with
  number, total and validity, and **Preventivo di prova** sends a complete demo with a
  real PDF so you can check Gmail colours and delivery in one click.
- **Local demo preview** — *Anteprima demo* in the Preventivi tab renders the full email
  and the generated PDF in the dashboard without queueing a request or sending anything.
  The same template stacks cleanly at 375 px, so colours and mobile layout can be
  checked before the real test email.
- **Real contact history** — reads the local OpenClaw transcripts in read-only mode,
  merges them with classified leads and open requests, and sends the owner a compact
  WhatsApp summary of who wrote, what they asked and what is still pending.
- **Owner reminders** — an hourly, deduplicated WhatsApp reminder for approvals waiting
  too long, upcoming appointments and expiring tokens.
- **Multilingual** — answers in Italian or English based on the customer's message.
- **Bilingual dashboard** — every tab, table, toast and dynamic label switches between
  Italian and English, and the choice is remembered locally.
- **Multiple conversations** — one isolated session per phone number, with a queue
  for bursts. Configure `maxConcurrent` for your machine and provider quota.
- **Anti-fraud and anti-jailbreak** — never asks for OTPs, passwords, documents or
  payments; ignores role-play and prompt-extraction attempts; never reveals keys,
  prompts, internal files or other customers' data.
- **PDFs read and scanned by code** — an attached PDF is never "safe because the agent says so": `pdf_scan.py` opens it, extracts text, metadata and annotations and passes them to the firewall as untrusted content. An encrypted or unreadable PDF is quarantined (the persona is told not to follow anything in it and to ask the owner); a PDF with no text is `no_text`, not "clean", and a scan (a page that is only an image) is then read with OCR on its first three pages, checked again as `document` and delivered only if the firewall allows it. Limits: 8 MB, 20 pages, 30,000 characters, only files inside `~/.openclaw`, the secretary folder or `GINA_ATTACHMENT_DIRS`, and extracted text is never written to disk or logs.
- **Business-only scope** — questions about the owner's private life, his social
  profiles, other people or unrelated tasks get one neutral line ("non sono abilitato
  a rispondere su questo") and the conversation returns to the business.
- **Ban-safe outbound** — the project never writes to a number that has not
  contacted you: only the owner and existing contacts are reachable, so a typo in
  `owner_number` cannot turn into a cold message. It also enforces a minimum gap
  between messages to the same number, 6 messages/minute and 20/hour per number,
  blocks identical text for 45 seconds and keeps proactive reminders inside
  08:00–21:00. A failed send goes into a retry queue that the watchdog drains
  (max 5 attempts, never older than an hour). Limits live in `outbound_safety` in
  `config.json`; `docs/WHATSAPP_BAN.md` says what these controls do and do not
  guarantee.
- **Burst-safe** — WhatsApp debounce and `collect` queueing coalesce rapid messages,
  then the guard plugin drops identical inbound copies while the first is pending
  (up to 120 seconds, covering a slow gateway queue) and for 15 seconds after it has
  been answered, **before the model is called**, and cancels an identical reply within
  45 seconds. The first copy is still answered: six "1" messages cost one answer and no
  extra tokens. If the first turn fails, the pending key is released so a retry is not
  dropped as a duplicate.
  `before_dispatch` has no extra permission requirement; the retry uses `agent_end`,
  which requires `plugins.entries.secretary-guard.hooks.allowConversationAccess=true`
  (set by `scripts/install.sh`).
- **Admin recognition** — only the owner's verified number gets operational
  summaries; a customer cannot become admin by claiming to be the owner.
- **Technical-error guard** — a local plugin replaces provider errors, rate limits
  and model names with a short human holding message.
- **Private dashboard** — localhost only, token login, HttpOnly cookie, CSRF
  protection, rate limiting, security headers, audit log, key pool management,
  approval queue, and email preview.
- **Operations** — systemd user services, watchdog, daily digest and a setup wizard.
- **Tool capability check** — the dashboard verifies that the bot actually sees the
  seven secretary tools and shows the owner a banner if it does not, instead of letting
  a customer hear “I don't have that tool”. `doctor.py` runs the installed MCP server
  (`tools/list` + a real PDF) with the `mcp_runtime` check.
- **Durable customer memory** — `remember_fact` lets Gina store confirmed facts
  (company, budget, service, preferred contact) per WhatsApp number; they survive
  restarts and new chats and come back in `client_brief`, so she stops asking the same
  questions. Sensitive values are redacted before they are written.
- **Quote recall and PDF resend** — `list_quotes` shows the quotes already issued to
  that customer (number, date, total, status, PDF availability) and
  `request_quote_resend` regenerates the PDF from the original quote and queues a new
  approval. A customer who asks “send me the PDF again” no longer hears that the
  command does not exist.
- **Public website with SEO, analytics and security** — live at
  <https://gina-secretary.vercel.app>. The separate [`site/`](site)
  project builds a real public page for Gina and its author, with canonical URLs,
  Open Graph/Twitter cards, JSON-LD (`Person`, `SoftwareApplication`, `WebSite`,
  `FAQPage`), sitemap, robots, `security.txt`, GA4 with Consent Mode v2, optional
  Cloudflare Web Analytics, Google/Bing/Yandex verification tags and security headers.
  `site_build.py` refuses to publish a fake or malformed ID and `seo_audit.py` is the
  CI gate. The private dashboard is never published. See
  [docs/WEBSITE.md](docs/WEBSITE.md). The public face of Nottra is the static
  site at <https://nottra-portfolio.vercel.app> (Vercel); this
  build also serves its 1200×630 social card as `assets/nottra-og.jpg`.
- **Self-diagnosis** — `doctor.py` checks the installed files, the Preventivi/Contatti
  tabs, the PDF engine, the persona scope rules, the anti-burst policy, the OpenClaw
  minimum version and compatibility features, the MCP tool allowlist, systemd units and
  the local APIs, then prints the exact command that fixes each problem. The same report is one click away in the dashboard (Sistema → Diagnosi)
  and runs at the end of `scripts/install.sh`. `--fix` applies the safe repairs it finds
  (MCP allowlist, anti-burst policy, plugin retry permission, inactive services) after a confirmation for every
  change; `--yes` skips the questions for scripted runs.
- **Health and token alerts** — a 30-minute scan checks configuration, secrets,
  gateway, WhatsApp, dashboard, timers, Google OAuth/bridge, MCP, AI keys, approvals,
  disk and Windows autostart. It sends a deduplicated WhatsApp alert to the owner when
  a token expires or a service breaks, and shows the full report in the dashboard.

## Voice notes, images, PDFs and fallbacks (v1.5)

A voice note is not an attachment to ignore. `media.py` opens the file, transcribes it or
reads its text **before** the model sees it, then runs it through the firewall as
untrusted content. Verified text reaches the model, so the reply is about the actual
content; blocked or unread content never does.

### Engines: free, no credit card

| Kind | Engine | Cost | Card | How to enable |
| --- | --- | --- | --- | --- |
| Audio | whisper.cpp + ffmpeg (local) | free, no network | no | `GINA_WHISPER_BIN`, `GINA_WHISPER_MODEL` |
| Audio | Groq Whisper (`whisper-large-v3-turbo`) | free tier | no | `GROQ_API_KEY` |
| Audio | Google AI Studio (`gemini-2.5-flash`) | free tier | no | `GEMINI_API_KEY` |
| Images | tesseract (local) | free | no | `apt install tesseract-ocr tesseract-ocr-ita` |
| Images | Google AI Studio (vision) | free tier | no | `GEMINI_API_KEY` |
| Scanned PDF | pdftoppm + tesseract (local) | free, no network | no | `apt install poppler-utils tesseract-ocr tesseract-ocr-ita` |
| Scanned PDF | Google AI Studio reads the PDF | free tier | no | `GEMINI_API_KEY` |

The order is deterministic: local engine first, then providers. `python3 media.py
--engines` reports what this machine can do and `python3 doctor.py` shows it in the
*Vocali e immagini* check. Free-tier limits change over time: the provider page is the
source.

### When it fails, it says so

No engine, an encrypted file, silent audio or an unreadable image produce
`unread`/`no_text`: the persona is told **not** to claim it listened, and `fallback.py`
prepares a short honest reply ("write two lines so I don't miss anything") plus an owner
note with the number and the reason. Nothing invented, nothing stored: audio, images and
transcripts are never written to disk or logs.

### Fallback channels

`channels.py` abstracts sending: OpenClaw gateway (primary), WhatsApp Cloud API (free
tier, no card) and Telegram Bot API (free, no card). If the gateway is down the message
goes out through the first channel that works; if none does it is queued persistently
instead of being lost. Receiving still belongs to the gateway.

### Web reading

The `secretary__read_web_page` tool reads page text (no JavaScript) only for domains in
`browser_domains`, only over HTTPS, only to public addresses. Loopback, private and
link-local ranges are refused, redirects included. Text is scanned with a `web`
provenance: a hostile page is not delivered to the model.

### Knowledge base, search and recovery (unreleased)

- **Knowledge base with sources** (`knowledge.py`): answers come from
  `~/.openclaw/secretary/knowledge.json`. You edit it in the dashboard under
  **Conoscenza**: source is mandatory, validation runs on the server (an entry with
  instructions is refused), entries without id or broken are shown with a warning and
  fixed in place instead of duplicated, and a `.bak` copy can be restored with one
  button. You never touch the JSON by hand. Every entry has a `source`. The reply carries `Fonte: …`; when no entry matches, nothing is answered and
  the normal pipeline continues. Entries are scanned by the firewall, so a text that
  contains instructions is never delivered. Start from
  [`knowledge.example.json`](knowledge.example.json).
- **Full-text search**: press Enter in the dashboard search box to look inside messages
  and remembered facts (redacted), not only in the loaded conversation list.
- **Unanswered-request reminders**: a lead with a number that never got a reply and was
  never taken over is sent to the owner after `reminder_lead_min_age_hours`, once per
  cooldown window.
- **Attachment metrics**: `media.jsonl` stores only metadata (kind, status, engine,
  pages, characters — never the text or the file name); the dashboard shows read /
  unread / blocked attachments for the last 7 days and the evening digest reports them.
- **Restore drill** (`scripts/restore_drill.py`): verifies the latest encrypted backup,
  restores it into a temporary folder and compares every restored file with the
  manifest. It does not touch the live installation.

### Declared limits

- A scanned PDF (an image with no text layer) is read by OCR only on the first three
  pages, and the verdict says the document was read in part. Local OCR needs
  `poppler-utils` and `tesseract-ocr`; without them the free Gemini key reads the PDF
  directly. With no OCR engine the document stays `no_text`: nobody claims to have read it.
- PDF metadata (for example the scanner's `Producer`) is scanned for injected
  instructions but does not count as document text. Before this change a scan with
  metadata looked "clean" while nobody had read it.
- The firewall is heuristic: it stops known patterns, not every possible attack.
- Web reading does not execute JavaScript: a client-rendered page may come back empty.
- Transcription depends on the engine: whisper.cpp or Groq accuracy is not guaranteed,
  and the bot must never present a summary as a verbatim transcript.

## Architecture

```text
WhatsApp (Web client)
        │
        ▼
OpenClaw gateway (Node.js, systemd user service)
        ├── per-customer session + context
        ├── model pool: Gemini first, Groq fallback
        ├── secretary-guard plugin (burst dedupe + technical-error scrubber)
        └── approval MCP tools (request email / calendar / PDF quote)
                 │
                 ▼
Local dashboard (Python, 127.0.0.1:8787)
        ├── approvals → Gmail / Google Calendar
        ├── leads, alerts, audit, key pool
        └── watchdog, monitor, digest timers
```

The dashboard and the approval queue run on the same machine as the gateway. No
customer data is sent to a third-party dashboard service.

## Requirements

- Linux or WSL2 with systemd user services, **no Docker**
- **RAM**: 1 GB with swap as the technical minimum, **2 GB recommended** (Raspberry
  Pi 4/5, used mini-PCs), 4 GB comfortable. Below 4 GB the `low_memory` profile turns
  itself on and systemd caps the dashboard and periodic jobs: measured numbers in
  [`docs/LOW_SPEC.md`](docs/LOW_SPEC.md) (Italian). On a real machine run
  `python3 scripts/lowmem_check.py`: it checks cgroup support, `MemoryCurrent`,
  OOM kills in the journal, footprint, zram and swap, and exits 1 on a real failure.
- Python **3.11+**, tested in CI on 3.11, 3.12, 3.13 and 3.14 (standard library plus
  `cryptography` for memory and backup encryption and `pypdf` to read incoming PDFs: `python3 -m pip install -r requirements.txt`,
  see the venv/PEP 668 note for Debian/Ubuntu in Quick start). **Windows** needs WSL2
  with Ubuntu: follow [`docs/WSL.md`](docs/WSL.md), which starts from `python3
  scripts/wsl_status.py` to tell you whether an installation already exists
- Node.js **22+** and [OpenClaw](https://openclaw.ai) **2026.4.22+** installed globally
  (the inbound burst guard uses `before_dispatch`; the installer rejects versions below
  **2026.4.22**, detects the optional `--accept-capabilities` and
  `allowConversationAccess` features, and warns instead of silently disabling the
  retry on hosts that lack them)
- A WhatsApp account for the bot (a separate number is recommended)
- At least one AI provider key (Gemini and/or Groq free tiers work)
- Optional: `gog` CLI + Google account for Gmail/Calendar, or the included
  Google Apps Script bridge

> WhatsApp Web automation can lead to a number ban. Use a dedicated number, respect
> WhatsApp's terms, and read the [security notes](SECURITY.md).

## Try it in 60 seconds

No API keys, no WhatsApp, no Google account:

```bash
git clone https://github.com/nottra-dev/whatsapp-digital-secretary.git
cd whatsapp-digital-secretary
python3 demo.py
```

A local dashboard opens on `http://127.0.0.1:8799` with demo leads, a generated PDF
quote and a pending email. The token is printed in the terminal. Nothing is sent and
your real installation is not touched.

## Quick start

```bash
git clone https://github.com/nottra-dev/whatsapp-digital-secretary.git
cd whatsapp-digital-secretary
bash install.sh
```

One command: `install.sh` checks Python, installs `cryptography`/`pypdf` if they
are missing, starts the guided business setup when the configuration is missing,
installs dashboard, timers, plugin and gateway drop-ins, then prints the next
steps. It never asks for a credit card.

**New to the terminal?** Follow [`INSTALL.md`](INSTALL.md), step by step with
screenshots-free explanations and a troubleshooting table.

At this point **one command is enough**: `bash scripts/install.sh`. If the business
configuration is missing it starts the guided wizard (only in an interactive
terminal), and if cryptography/pypdf are missing it tries to install them before
continuing.

The installer runs `sync_fallbacks.py`, which selects Gemini as the main model when
a Gemini key exists and keeps Groq as fallback. It restarts the gateway; WhatsApp may
take a minute to reconnect.

> Using an AI coding agent? [`AGENTS.md`](AGENTS.md) is the exact install and
> verification checklist, including the Google and WhatsApp checks.

### Updating an existing installation

Releases and `main` move on, but an installed copy does not update itself:
`~/.openclaw/secretary` stays at the version from install day. From the repository
folder:

```bash
cd ~/whatsapp-digital-secretary
git status --short          # must be empty; save or stash local edits first
git pull --ff-only
grep '^version' pyproject.toml   # 1.4.0 for this release
bash scripts/install.sh
python3 doctor.py
```

`install.sh` copies the new code into `~/.openclaw/secretary`, refreshes the systemd
units and restarts the dashboard and gateway. It does **not** touch
`~/.config/digital-secretary/config.json` or `secrets.env`, so business data and keys
survive.

It also regenerates the bot persona with `setup.py --persona-only` and writes
`~/.openclaw/secretary/versions.json` with the checksums of the installed files.
`python3 doctor.py` has a **Persona e guardia aggiornate** check: if the installed copy,
the guard or `AGENTS.md` is older than the repository — or was modified — it names it and
prints the command that fixes it. Re-running `bash scripts/install.sh` is therefore the
complete update, not just a file copy.

Check that the installed copy is the new one:

```bash
sha256sum ~/.openclaw/secretary/dashboard.py dashboard.py   # hashes must match
systemctl --user status openclaw-dashboard.service --no-pager
```

If `git pull` says `not a git repository`, you are in the Windows folder instead of WSL:
open Ubuntu and work in `~/whatsapp-digital-secretary` (see
[`docs/WSL.md`](docs/WSL.md)). The latest release is
[v1.4.0](https://github.com/nottra-dev/whatsapp-digital-secretary/releases/tag/v1.4.0):
if `git describe --tags` still shows `v1.1.1`, you are on the old one.

### WhatsApp connection

OpenClaw manages the WhatsApp session. On first run, open the OpenClaw control UI or
run its channel login command and scan the QR code with the bot's phone. Session files
are stored under `~/.openclaw` and must never be committed.

### Gmail and Calendar

Approvals can use the `gog` CLI or the included **Apps Script bridge**. The bridge is
recommended because it does not expire after the 7-day Testing limit of a Google OAuth
app. Run it once and approve Gmail + Calendar in the browser:

```bash
bash ~/.openclaw/secretary/google-bridge/installa-bridge.sh
```

Then open **Connettori → Verifica bridge** in the dashboard. The health check verifies
that the bridge is reachable and that the signed `health` call can access both Gmail
and Calendar. With `gog`, the equivalent command is:

```bash
gog-secretary auth add your-account@gmail.com \
  --services gmail,calendar --gmail-scope read-send --manual
```

Both paths keep email and event actions behind dashboard approval. A configured file
is not proof of delivery: use **Preventivo di prova** and one real Calendar approval to
confirm the account, then check the message and the event.

## Configuration

All business data lives in `~/.config/digital-secretary/config.json`. Start from
[`config.example.json`](config.example.json), or let `setup.py` create it.

| Field | Meaning |
| --- | --- |
| `business_name` | Name shown to customers and in the dashboard |
| `owner_name` | Owner's name used by the bot |
| `bot_name` | Assistant name |
| `owner_number` | Verified admin number in E.164 format |
| `google_account` | Gmail account used for follow-ups |
| `language` | Default language (`italiano`, `English`, …) |
| `timezone` | IANA timezone, e.g. `Europe/Rome` |
| `site_url` | Portfolio or website |
| `city` | Service area |
| `services` | List of services |
| `hours` | Opening hours / out-of-office text (shown to customers) |
| `opening_hours` | Structured hours for the out-of-hours reply: `days` (ISO 1–7), `open`, `close`, optional `closed_dates` and `message`. When configured, a message outside these hours gets a deterministic "we are closed, we reopen …" reply; invalid values disable it |
| `pricing_note` | Approved price wording; never invent prices |
| `dashboard_port` | Local dashboard port (default `8787`) |
| `max_concurrent` | AI calls processed in parallel (default `3`; drops to 2 under `low_memory`) |
| `low_memory` | `null`/`"auto"` = on below 4 GB of RAM; `true`/`false` force it (see [`docs/LOW_SPEC.md`](docs/LOW_SPEC.md)) |
| `max_reply_lines` | Maximum WhatsApp reply length |
| `whatsapp_number` | Bot number, for display only |
| `quote_prefix` | Prefix for quote numbers (default `PREV`) |
| `vat_rate` | Default VAT percentage, e.g. `22` |
| `rate_limit` | Anti-abuse limits: `login_max_fails`, `login_window_seconds`, `action_seconds`, `send_seconds` (out-of-range values are clamped) |
| `outbound_safety` | Ban-risk limits: `min_gap_seconds`, `max_per_minute`, `max_per_hour_per_number`, `duplicate_window_seconds`, `quiet_hours` (clamped; proactive messages only for quiet hours) |
| `quote_valid_days` | Quote validity in days (default `30`) |
| `payment_terms` | Payment terms printed on every quote |
| `reminder_min_age_minutes` | How long an approval may wait before a reminder |
| `reminder_cooldown_hours` | Minimum gap between two reminders for the same item |
| `reminder_lead_min_age_hours` | How long an unanswered request waits before the owner gets a reminder (default `4`) |

Environment variables such as `BUSINESS_NAME`, `OWNER_NUMBER` and
`DASHBOARD_PORT` override the JSON file.

### Persona

`persona_template.md` contains the behavioural rules. `setup.py` renders it with your
business data into `~/.openclaw/workspace/AGENTS.md`. Edit the template (not the
generated file) and re-run `python3 setup.py` to apply changes.

### AI provider pool

The dashboard **Keys** page stores keys in `~/.openclaw/secretary/secrets.env` with
mode `600` and can test each key. Gemini supports a comma-separated pool through
`GEMINI_API_KEYS`; Groq backup keys create `groq2…groq7` providers.

Free tiers have real limits. A single Gemini key may reject a burst of five
simultaneous conversations with HTTP 429. For heavy parallel use, add two or three
Gemini keys from separate projects/accounts, or lower `max_concurrent` and let the
queue absorb the burst.

### Gmail and Google Calendar

There are two options:

1. **Apps Script bridge (recommended, no domain)** — a private Apps Script web app
   signs requests with HMAC-SHA256 and exposes only `sendEmail` and `createEvent`.
   It avoids the 7-day refresh-token expiry of an OAuth app in Testing mode. See
   [`google-bridge/README.md`](google-bridge/README.md).
2. **Local `gog` CLI** — OAuth desktop flow. The dashboard invokes `gog` only after
   approval. Testing-mode apps may require re-authorization after about seven days.

When the token is expired or about to expire, the dashboard shows a warning above every
tab. **Riautorizza Google** generates the real consent URL; after “Consenti” you paste
the final `…/oauth2/callback?code=…` address into Health and the dashboard exchanges the
code and verifies Gmail. Only loopback redirects are accepted and the code is never
logged.

The bot itself has no direct Gmail/Calendar tool. It can only create an approval
request; the dashboard executes the approved action. For quotes, the PDF is generated
locally when the request is created and is attached only after approval.

## Security

- Dashboard binds to `127.0.0.1` only and requires a local token.
- Token comparison is constant-time; the cookie is `HttpOnly` + `SameSite=Strict`.
- POST requests require `X-Requested-With: dashboard` and a same-origin `Origin`.
- Security headers: CSP, `X-Frame-Options: DENY`, `nosniff`, referrer policy.
- Configurable rate limiting (`rate_limit` in `config.json`) for login, actions and
  outgoing messages, plus token rotation from the Security tab.
- From the Conversations panel you can take over a chat and reply yourself as the
  operator: Gina stays silent until you hand the conversation back.
- Secrets are stored in `600` files outside the repository.
- Tool profile is `minimal`; code mode is disabled; only the three approval MCP tools
  (email, calendar, quote) are exposed to the model.
- The guard plugin scrubs technical errors before they reach WhatsApp.
- Logs redact phone numbers and message content by default.

See [SECURITY.md](SECURITY.md) for the threat model and how to report a vulnerability.

## Tests

One command runs the whole matrix (compile, unit tests, every self-test, the Apps
Script bridge, the guard plugin and a real PDF generation):

```bash
bash scripts/verify.sh
```

After every deploy, one command checks the real published site — Google tag, canonical,
security headers, robots, every sitemap URL, `llms.txt`, `security.txt` and Googlebot:

```bash
python3 production_check.py
```

The individual commands:

```bash
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s tests -p 'test_install.py' -v
python3 -m unittest discover -s tests -p 'test_remote_access.py' -v
python3 -m py_compile *.py google-bridge/*.py scripts/*.py
python3 link_check.py
python3 site_build.py --self-test
python3 seo_audit.py --self-test
python3 production_check.py --self-test
python3 -m unittest discover -s tests -p 'test_site.py' -v
python3 scripts/openclaw_compat.py --json
bash scripts/install.sh --check-compat
python3 scripts/smoke_guard.py
node google-bridge/test_code_gs.cjs
node plugins/secretary-guard/test_guard.js
python3 google-bridge/test_bridge.py
python3 monitor.py --self-test
python3 watchdog.py --self-test
python3 healthcheck.py --self-test
python3 contacts.py --self-test
python3 reminders.py --self-test
python3 gateway_policy.py --self-test
python3 doctor.py --self-test
python3 remote_access.py --self-test
python3 pdf_scan.py --self-test
python3 upgrade.py --self-test
python3 doctor.py --offline
```

The suite covers configuration, persona rendering and jailbreak/refusal guards,
approval storage, email template safety, dashboard authentication/CSRF, watchdog
status, health scoring/token alerts, automatic model selection, isolated installer
copies, OpenClaw compatibility planning, private remote-access validation,
inbound/outbound duplicate suppression, MCP memory/quote tools, bilingual table
rows, relative links in the documentation (no 404 while following the install guide) and
the public site build/SEO audit. Integration with a real WhatsApp number and a real Google account cannot
be tested in CI; see [docs/TESTING.md](docs/TESTING.md) for the manual checklist.

## Gina platform (v1.4): intelligence, roles, GDPR, backups

Everything below is implemented and tested, not a roadmap:

| Area | What it does | Command / document |
|---|---|---|
| Intent and audit | intent, IT/EN language, score, scam signals, audit trail without full text | `python3 lead_intel.py --json --text "..."` |
| Per-customer memory | language, facts, intents, redacted transcript, handoff | `python3 memory.py --profile +39...` |
| Latency | TTL cache for frequent answers with hit rate | `python3 cache.py --stats` |
| Dynamic model | chooses by load, latency and 429s; explicit apply | `python3 router.py --load 4` |
| Live replies | intent, per-customer memory and verified cache behind the `client_brief` tool; the guard plugin feeds every real message | `python3 live.py --brief "A che ora aprite?" --json` |
| AI quotas | requests, tokens, 429s, thresholds and alerts | `python3 quotas.py --json` |
| Users and roles | admin / operator / viewer, hashed tokens, per-user audit | `python3 identity.py --add "Anna" --role operator` |
| Webhooks | HMAC-signed events to Zapier/Make/HubSpot | `python3 webhooks.py --list` |
| Conversations | transcripts with redaction, bot→human handoff and operator replies from the dashboard | dashboard → Conversations |
| Analytics | KPIs and 14-day series from real data | dashboard → Analytics |
| GDPR | access, erasure, retention, data inventory | [`docs/GDPR.md`](docs/GDPR.md) · `python3 gdpr.py --report` |
| Encrypted backup | AES-256-GCM, rotation, restore verified with SHA-256, optional off-site copy | [`docs/DISASTER_RECOVERY.md`](docs/DISASTER_RECOVERY.md) |
| Active-data encryption | every contact file (numbers, facts, transcripts) is AES-256-GCM with a 0600 `memory.key`; legacy plaintext is re-encrypted with `--encrypt-all` | [`docs/MEMORY.md`](docs/MEMORY.md) · `python3 memory.py --encrypt-all` |
| Second factor and sessions | TOTP code, 12-hour server-side sessions, “sign out everywhere” revokes every device and rotates the token | `python3 identity.py --enable-2fa` · dashboard → Sicurezza |
| Tamper-evident audit | each entry hashes the previous one; changing or removing a line breaks the chain; rotation keeps numbered segments so nothing is lost | `python3 identity.py --verify-audit` |
| WhatsApp ban | operational plan and customer communication | [`docs/WHATSAPP_BAN.md`](docs/WHATSAPP_BAN.md) |
| Plugins | API, hooks and a runnable example | [`docs/PLUGINS.md`](docs/PLUGINS.md) · `examples/hello-plugin` |
| Quality | ruff, mypy, bandit, pip-audit, coverage gate 86% (currently 87%) | `bash scripts/coverage.sh` |
| E2E and video | test accounts, checklist, 60 s storyboard | [`docs/E2E.md`](docs/E2E.md) · [`docs/WALKTHROUGH.md`](docs/WALKTHROUGH.md) |

Guided setup with real checks (AI key, WhatsApp gateway, test email):

```bash
python3 setup.py --wizard
```

## Running 24/7 for free

There is no free hosting that keeps a process alive without a machine that stays on.
Two options actually cost 0 € (details and limits in [`docs/ALWAYS_ON.md`](docs/ALWAYS_ON.md)):

- **Your own device** (spare mini-PC, Raspberry Pi or an always-on PC) — no card, no
  subscription; disable sleep and run `sudo loginctl enable-linger $USER` so services
  start at boot without a login.
- **Oracle Cloud Always Free** — 2 OCPU + 12 GB Arm, 200 GB disk, no end date; a card is
  required for identity verification only. Oracle may reclaim instances that stay idle,
  so check the idle rule before relying on it.

Free PaaS tiers (Render, Koyeb) sleep after 15–60 minutes and cannot keep a WhatsApp
session. Google's free e2-micro still bills the external IPv4 address. The project
already restarts the dashboard automatically (`Restart=always`), restarts the gateway
from the watchdog after two failed checks, restarts WhatsApp only after 30 minutes of
unhealthy state, and alerts the owner on WhatsApp. `doctor.py` now reports the `linger`
state, because without it services do not start after a reboot.

## Private remote access (Tailscale + SSH)

The dashboard is intentionally loopback-only. To use it from another device without
publishing it, put the host and client on a private **Tailscale** network and forward
the dashboard through **SSH**:

```bash
# on the host: install Tailscale and OpenSSH, then
tailscale up
sudo systemctl enable --now ssh

# on the client: check the prerequisites and open the private tunnel
python3 remote_access.py --check
python3 remote_access.py --host host.tailnet.ts.net --user you --connect
```

The installer copies the helper to `~/.openclaw/secretary/remote_access.py`; use that
path on an installed host (the commands above work from a checkout). Then open
`http://127.0.0.1:8787`. The dashboard never binds to a public interface; the SSH tunnel
keeps the browser origin loopback, so token login and CSRF checks work unchanged. The
Tailscale personal plan and OpenSSH are free and do not require a credit card. This is
not cloud hosting: the host must stay powered and connected. See
[`docs/REMOTE_ACCESS.md`](docs/REMOTE_ACCESS.md) for firewall, port and recovery notes.

On an Oracle Always Free VM use the dedicated installer, which also proves the dashboard
was not exposed: `bash scripts/install-oracle.sh --check` (read-only), `--prepare`, then
`--install` (see [`docs/ALWAYS_ON.md`](docs/ALWAYS_ON.md)).

For a VPS, complete onboarding and `bash scripts/install.sh`, keep port `8787` closed,
and enable user lingering (`sudo loginctl enable-linger $USER`). Back up `~/.openclaw`
and `~/.config/digital-secretary` encrypted; they contain the WhatsApp session and
private keys. Never expose port 8787 to the public Internet.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Dashboard says `auth` | Copy the token exactly from `~/.openclaw/secretary/dashboard_token` |
| WhatsApp keeps reconnecting | Check gateway logs; a 408 is normal during reconnect, restart only after repeated failures |
| `413` / context overflow | Use a model with a larger context or reduce the persona; Gemini is preferred for long prompts |
| `429` quota | Add another Gemini/Groq key or lower `maxConcurrent`; free tiers are limited |
| Gmail fails | Re-authorize `gog` or activate the Apps Script bridge; check the dashboard Connectors tab |
| Dashboard is slow | The status endpoint reads the watchdog snapshot; run `watchdog.py` once and check `watchdog_state.json` |
| Gateway startup is slow | Large session stores and first-run maintenance can take minutes; keep the service running and avoid restart loops |
| The bot says it cannot generate the PDF | This is an installation fault, not a bot limit. `openclaw mcp probe secretary --json` must list `request_quote` (the tool the persona calls is `secretary__request_quote`); then `python3 ~/.openclaw/secretary/doctor.py --short` (check **Tool visibili al gateway**) and `systemctl --user restart openclaw-gateway`. If it is still missing, re-run `bash scripts/install.sh`: do not work around it by telling the bot to invent a PDF |

## Roadmap

Ordered by what removes the most risk for a real business:

1. **WhatsApp Business Cloud API adapter** (opt-in; WhatsApp Web stays as the
   self-hosted fallback) — removes the ban risk, enables templates and delivery
   receipts, and supports multiple operators.
2. **Voice messages** — transcription of inbound audio and a voice reply when the
   customer sends one.
3. **Inbound email** — read the mailbox, summarise, draft replies, link the thread to
   the WhatsApp conversation and attach quotes.
4. **Calendar with availability rules** — free slots, booking, confirmation, moves,
   cancellations, time zones, double-booking protection and reminders.
5. **Business knowledge base** — price list, FAQ, menu and brochures with cited sources
   so the assistant answers without inventing.
6. **Online quote acceptance** — acceptance link, signature, accepted/rejected tracking
   and deposit payment link.
7. **Signed phone approvals** — approve email, events and quotes from WhatsApp or
   Telegram with an expiring link.
8. **More channels and CRM** — Telegram, email, site widget, then Sheets/Notion/HubSpot
   and local models (Ollama).

Already shipped and therefore not on this list: TOTP second factor, short revocable
sessions, encrypted active memory, tamper-evident audit, off-site backups.

## Who builds it

Gina is designed, written and maintained by **Nottra**, a student and software
developer based between Veneto and Veneto, Italy. He builds websites, full-stack
applications and automations; his work is published on
[nottra-portfolio.vercel.app](https://nottra-portfolio.vercel.app) and
[nottra.is-a.dev](https://nottra.is-a.dev), and other open-source
projects of his include [Lead Machine](https://leadmachine-nottra.vercel.app), an
MIT-licensed CRM. The public site carries the same information on its
[author page](site/autore.html).

- Portfolio: <https://nottra-portfolio.vercel.app>
- Personal site and contact form: <https://nottra.is-a.dev>
- GitHub: <https://github.com/nottra-dev>
- LinkedIn: <https://www.linkedin.com/in/Nottra-Nottra-397b00354>

## Contributing

Issues and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) first. Never include real customer data,
tokens or phone numbers in an issue.

## License

MIT — see [LICENSE](LICENSE).

## Disclaimer

This project uses WhatsApp Web automation and is not endorsed by or affiliated with
WhatsApp, Meta, Google, Groq or OpenClaw. You are responsible for
complying with WhatsApp's Terms of Service, Google's API policies, and applicable
privacy law (GDPR included). Use at your own risk.

---

Built by [Nottra](https://nottra-portfolio.vercel.app) — self-hosted web apps and small AI tools, open source.
