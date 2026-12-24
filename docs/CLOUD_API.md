# Canale ufficiale WhatsApp Cloud API

> Italiano · [English](CLOUD_API.en.md)

Questa guida collega la segreteria alla **WhatsApp Cloud API di Meta**: nessun
WhatsApp Web, nessuna sessione da riscansire, nessun rischio di ban da client non
ufficiale. È il canale consigliato per un numero dedicato all'attività.

Non è una scorciatoia gratuita e illimitata: Meta regala **1.000 conversazioni di
servizio al mese per numero** (prezzi verificati a novembre 2026), poi ogni
conversazione di servizio costa **€ 0,0248** in Italia. Fuori dalla finestra di
24 ore dal messaggio del cliente servono template approvati, che sono a
pagamento. La segreteria resta gratuita e open source: il costo è di Meta.

## Come funziona

```text
Cliente WhatsApp
      │
      ▼
Meta Cloud API ──webhook firmato──► Caddy (HTTPS pubblico)
                                      │ solo /webhooks/whatsapp
                                      ▼
                          wa_server.py su 127.0.0.1:8790
                                      │ coda + dedupe
                                      ▼
                     OpenClaw /v1/chat/completions (loopback)
                                      │
                                      ▼
                     wa_cloud.send_text ──► Graph API ──► cliente
```

- `wa_server.py` verifica `X-Hub-Signature-256`, risponde `200` a Meta entro
  pochi millisecondi e mette il messaggio in coda. Un `wamid` già visto non
  produce una seconda risposta.
- L'agente OpenClaw riceve il testo con una sessione stabile per numero
  (`user=wa:<numero>`), quindi mantiene il filo della conversazione.
- La risposta esce da `wa_cloud.py`: messaggi lunghi spezzati a 4.096 caratteri,
  retry su `429`/`5xx`, errori tradotti (`outside_window`, `token_invalid`, …).
- Se l'agente non risponde, il cliente riceve una riga umana e l'errore finisce
  nel log, mai nel messaggio.

## 1. Creare l'app Meta

1. Apri <https://developers.facebook.com/apps> e crea un'app di tipo
   **Business**.
2. Aggiungi il prodotto **WhatsApp** e associa un **numero di test** (Meta ne
   fornisce uno) oppure il numero dedicato dell'attività.
3. In **WhatsApp → API Setup** annota:
   - **Phone number ID** (non il numero di telefono);
   - **WhatsApp Business Account ID** (facoltativo);
   - un **token di accesso** temporaneo per le prove. Per l'uso continuativo
     crea un utente di sistema e un token permanente.
4. In **Impostazioni app → Base** copia l'**App secret**: serve per verificare
   la firma di ogni webhook.

## 2. Scrivere le credenziali

Aggiungi i valori a `~/.openclaw/secretary/secrets.env` (permessi `600`). I nomi
sono gli stessi controllati da `doctor.py` e letti da `wa_cloud.py`: non
rinominarli.

```bash
WHATSAPP_CLOUD_TOKEN=...
WHATSAPP_PHONE_NUMBER_ID=1234567890
WHATSAPP_APP_SECRET=...
WHATSAPP_VERIFY_TOKEN=...      # inventato da te, es. openssl rand -hex 32
WHATSAPP_WABA_ID=...           # facoltativo
```

Poi verifica **senza stampare i valori**:

```bash
python3 ~/.openclaw/secretary/wa_cloud.py --check
python3 ~/.openclaw/secretary/wa_server.py --check
```

Il primo comando elenca solo i nomi presenti. Il secondo aggiunge lo stato
dell'endpoint agente e del servizio webhook.

## 3. Installare e avviare

```bash
bash scripts/install.sh
```

L'installer:

- copia `wa_cloud.py` e `wa_server.py` nella cartella della segreteria;
- accende `gateway.http.endpoints.chatCompletions.enabled` in `openclaw.json`
  **solo se** le credenziali WhatsApp sono presenti (chi usa WhatsApp Web non
  cambia nulla);
- abilita `openclaw-wa-webhook.service`, in ascolto su `127.0.0.1:8790`.

Comandi utili:

```bash
systemctl --user status openclaw-wa-webhook.service
journalctl --user -u openclaw-wa-webhook.service -n 50 --no-pager
curl -fsS http://127.0.0.1:8790/healthz
```

## 4. Pubblicare solo il webhook con Caddy

Meta deve raggiungere un URL **HTTPS pubblico**. Esponi soltanto la rotta del
webhook: dashboard, API e gateway restano su loopback.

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

Let's Encrypt richiede che il nome host punti già alla macchina. Apri solo le
porte 80 e 443; la 8790 e la 18789 non devono essere raggiungibili da Internet.

## 5. Iscrivere il webhook su Meta

In **WhatsApp → Configuration → Webhook**:

- **Callback URL**: `https://wa.example.com/webhooks/whatsapp`
- **Verify token**: lo stesso valore di `WHATSAPP_VERIFY_TOKEN`
- **Webhook fields**: almeno `messages`.

Meta esegue subito una `GET` con `hub.mode=subscribe`: se il token non
corrisponde, la risposta è `403` e l'iscrizione non viene salvata. Dopo
l'iscrizione invia un messaggio dal telefono di prova: deve comparire la
risposta dell'agente e una riga `webhook` in `~/.openclaw/secretary/wa_server.log`.

## 6. Prova end-to-end

```bash
# 1. Il server risponde?
curl -fsS http://127.0.0.1:8790/healthz

# 2. L'invio funziona? (numero che ha scritto nelle ultime 24 ore)
python3 ~/.openclaw/secretary/wa_cloud.py --send +393331112222 --text "Test Gina"

# 3. Un messaggio reale dal telefono del cliente deve produrre una risposta.
```

Controlla anche:

- firma errata → `403` e nessuna risposta (`signature_rejected`);
- stesso `wamid` consegnato due volte → una sola risposta (`duplicates`);
- riavvio del servizio a metà conversazione → i messaggi in coda ripartono e la
  memoria del cliente resta;
- `outside_window` nell'invio → il cliente ha scritto più di 24 ore fa: serve un
  template, non un retry.

## Limiti e cose da sapere

- **Finestra di servizio di 24 ore.** Fuori dalla finestra Meta accetta solo
  template approvati. La v1 non invia template proattivi.
- **1.000 conversazioni di servizio gratis al mese per numero.** Oltre, si paga.
  Senza metodo di pagamento valido i messaggi oltre la franchigia non vengono
  consegnati.
- **Il token del gateway è potere da operatore.** L'endpoint
  `/v1/chat/completions` esegue un turno normale dell'agente: resta su loopback,
  non pubblicarlo mai.
- **Media.** Il server non scarica gli allegati: passa all'agente una descrizione
  ("Il cliente ha inviato un'immagine…") e la didascalia, se c'è.
- **BSUID.** Meta può identificare un cliente con un ID opaco invece del numero.
  In quel caso il server non risponde al buio: registra `unsupported_sender`.
- **Log.** `wa_server.log` contiene eventi, numeri mascherati e motivi d'errore.
  Non contiene il testo dei messaggi né i segreti.

## Problemi frequenti

| Sintomo | Causa | Rimedio |
| --- | --- | --- |
| Meta non salva il webhook, `403` | `WHATSAPP_VERIFY_TOKEN` diverso | allinea il valore su Meta e in `secrets.env`, riavvia il servizio |
| `signature_rejected` nei log | App secret sbagliato o proxy che riscrive il corpo | usa l'App secret dell'app giusta; non trasformare il corpo in Caddy |
| `gateway_auth` | token gateway assente o diverso | `wa_server.py --check`, poi riavvia gateway e webhook |
| `outside_window` | cliente inattivo da oltre 24 h | serve un template approvato |
| `gateway_unreachable` | gateway spento o endpoint non abilitato | `systemctl --user status openclaw-gateway`, `wa_server.py --enable-chat-api` |
| Nessun messaggio nei log | webhook non iscritto o Caddy non instrada la rotta | ri controlla Callback URL e `messages` |

## Riferimenti

- Meta — prezzi Cloud API: <https://developers.facebook.com/docs/whatsapp/pricing>
- Meta — webhook e `X-Hub-Signature-256`: <https://developers.facebook.com/docs/graph-api/webhooks/getting-started>
- OpenClaw — OpenAI chat completions: <https://docs.openclaw.ai/gateway/openai-http-api>
