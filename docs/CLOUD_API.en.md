# Official WhatsApp Cloud API channel

> [Italiano](CLOUD_API.md) · **English**

This guide connects the secretary to **Meta's WhatsApp Cloud API**: no WhatsApp Web
session, no QR code to scan again and no ban risk from an unofficial client. It is the
recommended channel for a dedicated business number.

It is not a free unlimited shortcut: Meta gives **1,000 service conversations per month
per number** (prices checked November 2026), then each service conversation costs
**€0.0248** in Italy. Outside the 24-hour window since the customer's last message, only
approved templates are allowed and they are billable. The secretary stays free and open
source: the cost belongs to Meta.

## How it works

```text
WhatsApp customer
      │
      ▼
Meta Cloud API ──signed webhook──► Caddy (public HTTPS)
                                      │ /webhooks/whatsapp only
                                      ▼
                          wa_server.py on 127.0.0.1:8790
                                      │ queue + dedupe
                                      ▼
                     OpenClaw /v1/chat/completions (loopback)
                                      │
                                      ▼
                     wa_cloud.send_text ──► Graph API ──► customer
```

- `wa_server.py` verifies `X-Hub-Signature-256`, returns `200` to Meta in milliseconds
  and queues the message. A `wamid` seen before never produces a second reply.
- The OpenClaw agent receives the text with a stable session per number
  (`user=wa:<number>`), so it keeps the thread.
- Replies leave through `wa_cloud.py`: long messages split at 4,096 characters, retry
  on `429`/`5xx`, translated errors (`outside_window`, `token_invalid`, …).
- If the agent fails, the customer gets a human line and the error goes to the log,
  never to the message.

## 1. Create the Meta app

1. Open <https://developers.facebook.com/apps> and create a **Business** app.
   In the use-case step choose **Connect with customers through WhatsApp** (under
   *Business messaging*). If the option is missing, use **Other → Business** and add
   the **WhatsApp** product from the dashboard.
2. In **WhatsApp → API Setup** note:
   - **Phone number ID** (not the phone number);
   - **WhatsApp Business Account ID** (optional);
   - a temporary **access token** for tests. For 24/7 use, create a system user and a
     permanent token with `whatsapp_business_messaging` and
     `whatsapp_business_management`.
3. Add your own phone under **To → Manage phone numbers**; the test number can only
   message up to five verified recipients.
4. In **App settings → Basic** copy the **App secret**: it verifies every webhook
   signature.
5. Keep the values out of chat, screenshots and the repository.

## 2. Write the credentials

Add the values to `~/.openclaw/secretary/secrets.env` (mode `600`). The names are the
same ones checked by `doctor.py` and read by `wa_cloud.py`: do not rename them.

```bash
WHATSAPP_CLOUD_TOKEN=...
WHATSAPP_PHONE_NUMBER_ID=1234567890
WHATSAPP_APP_SECRET=...
WHATSAPP_VERIFY_TOKEN=...      # your own random value, e.g. openssl rand -hex 32
WHATSAPP_WABA_ID=...           # optional
```

Then check **without printing values**:

```bash
python3 ~/.openclaw/secretary/wa_cloud.py --check
python3 ~/.openclaw/secretary/wa_server.py --check
```

The first command lists only the names that are present. The second adds the agent
endpoint and webhook service status.

## 3. Install and start

```bash
bash scripts/install.sh
```

The installer:

- copies `wa_cloud.py` and `wa_server.py` to the secretary folder;
- enables `gateway.http.endpoints.chatCompletions.enabled` in `openclaw.json` **only
  if** WhatsApp credentials exist (WhatsApp Web users see no change);
- enables `openclaw-wa-webhook.service`, listening on `127.0.0.1:8790`.

Useful commands:

```bash
systemctl --user status openclaw-wa-webhook.service
journalctl --user -u openclaw-wa-webhook.service -n 50 --no-pager
curl -fsS http://127.0.0.1:8790/healthz
```

## 4. Publish only the webhook with Caddy

Meta needs a **public HTTPS** URL. Expose only the webhook route: dashboard, API and
gateway stay on loopback.

```caddyfile
wa.example.com {
    handle /webhooks/whatsapp {
        reverse_proxy 127.0.0.1:8790
    }

    handle {
        respond "Not found" 404
    }

    log {
        output file /var/log/caddy/wa-webhook.log
        format json
    }
}
```

```bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

Let's Encrypt needs the hostname to point to the machine already. Open only ports 80
and 443; ports 8790 and 18789 must not be reachable from the Internet. For a quick test
without a domain you can use `cloudflared tunnel --url http://127.0.0.1:8790`; the URL
changes at every start and is not for production.

## 5. Subscribe the webhook on Meta

In **WhatsApp → Configuration → Webhook**:

- **Callback URL**: `https://wa.example.com/webhooks/whatsapp`
- **Verify token**: the same value as `WHATSAPP_VERIFY_TOKEN`
- **Webhook fields**: at least `messages`.

Meta immediately sends a `GET` with `hub.mode=subscribe`: if the token does not match,
the response is `403` and the subscription is not saved. Then send a message from the
test phone: the agent reply must arrive and a `webhook` line must appear in
`~/.openclaw/secretary/wa_server.log`.

## 6. End-to-end test

```bash
# 1. Is the server up?
curl -fsS http://127.0.0.1:8790/healthz

# 2. Does sending work? (number that wrote within the last 24 hours)
python3 ~/.openclaw/secretary/wa_cloud.py --send +393331112222 --text "Test Gina"

# 3. A real message from the customer phone must produce a reply.
```

Also test:

- wrong signature → `403` and no reply (`signature_rejected`);
- same `wamid` delivered twice → one reply only (`duplicates`);
- restart the service mid-conversation → queued messages resume and customer memory
  stays;
- `outside_window` on send → the customer wrote more than 24 hours ago: a template is
  needed, not a retry.

## Limits and things to know

- **24-hour service window.** Outside the window Meta accepts approved templates only.
  v1 does not send proactive templates.
- **1,000 free service conversations per month per number.** Above that you pay. Without
  a valid payment method, messages above the allowance are not delivered.
- **The gateway token is operator power.** `/v1/chat/completions` runs a full agent turn:
  keep it on loopback and never publish it.
- **Media.** The server does not download attachments: it passes the agent a description
  ("The customer sent an image…") and the caption, if any.
- **BSUID.** Meta may identify a customer with an opaque ID instead of a phone number. In
  that case the server does not reply blindly: it logs `unsupported_sender`.
- **Logs.** `wa_server.log` contains events, masked numbers and error reasons. It does
  not contain message text or secrets.

## Common problems

| Symptom | Cause | Fix |
| --- | --- | --- |
| Meta does not save the webhook, `403` | different `WHATSAPP_VERIFY_TOKEN` | align Meta and `secrets.env`, restart the service |
| `signature_rejected` in logs | wrong App secret or proxy rewriting the body | use the App secret of the right app; do not transform the body in Caddy |
| `gateway_auth` | missing or different gateway token | `wa_server.py --check`, then restart gateway and webhook |
| `outside_window` | customer inactive for over 24 h | an approved template is needed |
| `gateway_unreachable` | gateway down or endpoint not enabled | `systemctl --user status openclaw-gateway`, `wa_server.py --enable-chat-api` |
| No messages in logs | webhook not subscribed or Caddy not routing | recheck Callback URL and `messages` |
| `unsupported_sender` | Meta sent an opaque BSUID | reply from the Meta inbox for now; BSUID support is not in v1 |

## References

- Meta — Cloud API pricing: <https://developers.facebook.com/docs/whatsapp/pricing>
- Meta — webhooks and `X-Hub-Signature-256`: <https://developers.facebook.com/docs/graph-api/webhooks/getting-started>
- OpenClaw — OpenAI chat completions: <https://docs.openclaw.ai/gateway/openai-http-api>
