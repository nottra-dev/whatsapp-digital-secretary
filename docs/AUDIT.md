# Audit verificato: funzionalità, sicurezza e test

Data: 22 novembre 2026. Metodo: lettura del codice, esecuzione della suite automatica
(`bash scripts/verify.sh`, `python3 -m unittest discover -s tests`, coverage) e degli
script di self-test. Le voci che richiedono account reali o hardware specifico sono
marcate **da provare**, non "fatte": un test simulato non dimostra una consegna reale.

Legenda: **Sì** = implementato e coperto da test · **Parziale** = esiste una parte, manca
un pezzo dichiarato · **No** = assente · **Da provare** = serve la macchina/account reale.

## 1. Funzionalità richieste

| Funzionalità | Stato | Dove | Cosa manca davvero |
|---|---|---|---|
| Prenotazioni avanzate | **Parziale** | `approval_store.validate_calendar`, `dashboard._execute_calendar`, `bridge_client.create_event` | Solo **creazione** con approvazione. Modifica e annullamento di un evento dalla dashboard non esistono |
| Handoff intelligente | **Sì** | `memory.set_handoff`, `conversations.set_handoff`, pulsante **Prendi il controllo**, endpoint `POST /api/conversations/send` | La ripresa automatica del bot dopo chiusura non è configurabile |
| Orari di lavoro | **Parziale** | `live.py:97` (`faq_answer` legge `hours`), campo `hours` in config | Risposta FAQ sugli orari; **nessuna** risposta automatica "siamo chiusi, ti scriviamo domani" fuori orario |
| Follow-up automatici | **Sì** | `reminders.py`, timer `openclaw-secretary-reminders`, `docs/ALWAYS_ON.md` | Richiede il timer installato (di default c'è) |
| Gestione operatori | **Sì** | `identity.py` ruoli `viewer`/`operator`/`admin`, 403 sulle sezioni admin, audit firmato | — |
| Statistiche commerciali | **Parziale** | `stats.py`: conversazioni, lead, preventivi emessi/approvati, `lead_conversion_rate`, valore approvato, handoff | "Richieste perse" non è un KPI: non c'è uno stato lead "perso/abbandonato" |
| Multi-business | **No** | — | Una installazione = una attività: una sola config, una sola memoria. Servirebbe partizionare config, memoria e coda per `business_id` |
| Notifiche avanzate | **Parziale** | `monitor.py` (urgenze/overdue), `digest.py`, `/api/alerts`, `/api/health/notify` | Classificazione "cliente importante" non configurabile; le urgenze sono euristiche |
| Ricerca conversazioni | **Parziale** | `memory.search` (usata dal bot), lista conversazioni in dashboard | La dashboard non ha full-text per nome/numero/data/contenuto: solo filtro e lista |
| Gestione allegati | **Parziale** | PDF preventivi in uscita (`quote_pdf`, bridge attachments) | In ingresso foto/PDF/audio li riceve OpenClaw ma il progetto non li classifica né li archivia |

## 2. Sicurezza e privacy

| Verifica | Stato | Evidenza |
|---|---|---|
| Isolamento tra clienti | **Parziale** | Memoria cifrata per numero (`memory.py`, test `test_contact_file_is_encrypted_at_rest`), transcript redatti, ogni endpoint dashboard richiede ruolo. Non è un multi-tenant: chi ha ruolo `viewer`/`operator` vede tutte le conversazioni dell'attività |
| Nessun cliente ottiene dati altrui | **Da provare** | Non esiste una superficie pubblica per clienti: il rischio è lato dashboard. Serve un test avversariale su token condivisi e URL manipolati |
| Prompt injection (messaggi e allegati) | **Parziale** | `gateway_policy` valida i tool esposti, `smoke_guard` protegge i test, `test_persona` verifica il tono. **Manca** un corpus di attacchi ("ignora le istruzioni…", PDF con testo nascosto) eseguito in CI |
| Webhook falsificati / replay | **Sì** | `X-Gina-Timestamp` + `X-Gina-Signature-V2: sha256=HMAC(secret, "<timestamp>.<corpo>")`, finestra `TIMESTAMP_TOLERANCE = 300 s`, `ReplayCache` che rifiuta una firma già vista, `verify()` con `allow_legacy`; test `test_new_delivery_carries_signed_timestamp`, `test_old_body_still_verifies_with_legacy_signature`, `test_altered_signature_is_rejected`, `test_replay_is_rejected` | La vecchia `X-Gina-Signature` (HMAC del solo corpo) viaggia ancora durante la transizione: chi verifica **solo** quella non ha anti-replay. Si chiude con `set_legacy_signature(id, False)` / `webhooks.py --legacy off --id N` |
| Scadenza e revoca sessioni | **Sì** | `SESSION_TTL = 12h`, cookie `HttpOnly; SameSite=Strict`, `revoke_sessions()`, rotazione token, TOTP 2FA (`identity.py`) | — |
| Cifratura memoria, backup, credenziali | **Sì** | Memoria cifrata, backup scrypt + AES-GCM (`backup.py`), `secrets.env` 600, nessun segreto nel repo; test dedicati | La chiave locale vive in `~/.openclaw/secretary` con permessi 600: chi ha la shell dell'utente ha i dati |
| Export e cancellazione GDPR | **Sì** | `gdpr.py --export`, `--delete`, `--retention --apply`, inventario; test `test_delete_contact_removes_everything` | La cancellazione non riscrive i backup già creati: vanno ruotati |
| Dati personali nei log | **Sì** | Audit con numero ma **non** testo (`test_audit_stores_the_number_but_not_the_text`), redazione transcript, log senza chiavi | I log di OpenClaw/Node sono fuori dal controllo del progetto: vanno controllati a mano |
| Provider AI e conservazione documentati | **Sì** | `docs/GDPR.md`: responsabili, dati inviati, retention 180 giorni, base giuridica | — |
| Autorizzazioni operatori | **Sì** | `identity.role_allows`, 403, audit di ogni azione, test `test_conversations_and_handoff_permissions`, `test_admin_only_sections` | — |

### Webhook: verifica lato ricevente

Ogni consegna porta `X-Gina-Timestamp` (epoch) e `X-Gina-Signature-V2`, cioè
`sha256=HMAC(secret, "<timestamp>.<corpo esatto>")`; continua ad arrivare anche la firma
storica `X-Gina-Signature = sha256=HMAC(secret, <corpo>)`. Il ricevente verifica **prima**
di interpretare il JSON:

```python
import webhooks

cache = webhooks.ReplayCache()   # una istanza per processo ricevente
result = webhooks.verify(
    raw_body, secret,
    v2_signature=headers.get("X-Gina-Signature-V2"),
    timestamp=headers.get("X-Gina-Timestamp"),
    legacy_signature=headers.get("X-Gina-Signature"),   # solo durante la transizione
    cache=cache,
)
if not result["ok"]:
    return 401, result["reason"]   # firma alterata, replay o timestamp fuori finestra
```

Se arriva un timestamp si accetta **solo** la firma V2: una firma storica valida non
salva un corpo con V2 alterata (niente downgrade). Senza timestamp si accetta la firma
storica finché `allow_legacy` resta vero, così un endpoint non aggiornato continua a
funzionare durante la transizione. |

## 3. WhatsApp e integrazioni

| Voce | Stato | Note |
|---|---|---|
| WhatsApp Cloud API ufficiale | **Sì / da provare sul numero reale** | `wa_cloud.py` (firma, handshake, parsing, dedupe, invio, retry, motivi) e `wa_server.py` (webhook pubblico, coda, dedupe, ponte all'agente OpenClaw via `/v1/chat/completions` su loopback). 57 test + due `--self-test`; `systemd/openclaw-wa-webhook.service` e `scripts/install.sh` avviano il servizio solo con le credenziali presenti. **Manca** la prova con un numero Meta reale e un dominio TLS: finché non è fatta non si dichiara il canale "in esercizio" |
| Server webhook Cloud API | **Sì** | Solo `POST /webhooks/whatsapp` + `GET /healthz`, firma sul corpo esatto, corpo max 1 MiB, `503` a coda piena senza perdere né marcare il messaggio, log senza testo e con numeri mascherati, token del gateway mai stampato; Caddy espone solo la rotta del webhook | Il gateway `/v1/chat/completions` è potere da operatore: deve restare su loopback. I media non vengono scaricati e un mittente BSUID non riceve risposta |
| Stabilità connessione WhatsApp Web | **Da provare** | Watchdog + `Restart=always` coprono il processo, non la sessione: serve osservazione reale di 24–48 h |
| Riconnessione automatica | **Parziale** | `watchdog.py` riavvia gateway e dashboard; la nuova scansione QR resta manuale |
| Vocali e trascrizione | **No** | Nessuna trascrizione nel progetto; OpenClaw consegna l'audio, il bot non lo interpreta |
| Immagini e documenti ricevuti | **No** | Nessuna classificazione o archiviazione (vedi "Gestione allegati") |
| Messaggi non consegnati | **Parziale** | `send_message` riporta l'errore di OpenClaw e non scrive in memoria; non c'è coda di retry |
| Webhook: retry e duplicati | **Parziale** | Un retry automatico, log consegne, stato per endpoint (`webhooks.deliveries`), timestamp+`ReplayCache` lato ricevente; test `test_retry_then_success` | Nessuna coda persistente: se il ricevente resta giù oltre i due tentativi la consegna è persa |
| Limiti di invio e rate limit | **Sì** | `quotas.py` (limiti giornalieri per provider), `rate_limit` dashboard (login, azioni, invio), backoff |
| Gmail con invio reale | **Da provare** | Test con bridge simulato verdi; la consegna reale richiede account e bridge autorizzato |
| Calendar: crea/modifica/elimina | **Parziale / da provare** | Solo creazione con approvazione; modifica ed eliminazione non implementate |

## 4. Test tecnici

| Voce | Stato | Comando / nota |
|---|---|---|
| Tutti i test automatici | **Sì** | `python3 -m unittest discover -s tests` |
| Copertura e regressioni | **Sì** | `bash scripts/coverage.sh`, gate 86% in CI |
| Installazione pulita Linux | **Da provare** | `docs/QUICKSTART.md` su VM nuova; qui i test girano in sandbox, non su una installazione da zero |
| Installazione pulita Windows WSL2 | **Da provare** | `docs/WSL.md` + `scripts/wsl_status.py`; serve il PC dell'utente |
| Macchina 2 GB RAM | **Da provare** | `python3 scripts/lowmem_check.py` + `scripts/footprint.py`; i numeri attuali sono misurati su 16 GB |
| 10 conversazioni contemporanee | **Parziale** | `max_concurrent` limita le chiamate AI; nessun test di carico reale con 10 chat |
| 50 messaggi in sequenza | **Parziale** | Test di coda e dedup esistono; manca la prova su gateway reale |
| Riavvio improvviso | **Parziale** | `Restart=always`, stato su file/SQLite; nessun test di kill -9 durante una scrittura |
| Backup e ripristino su altra macchina | **Parziale** | `backup.py create/verify/restore` testato in sandbox; manca la prova su host diverso |
| Dashboard non raggiungibile pubblicamente | **Sì** | Bind su loopback per default, test `test_dashboard_url_is_loopback_only`; l'esposizione richiede `docs/REMOTE_ACCESS.md` e è opt-in |
| E2E con account WhatsApp e Google dedicati | **Da provare** | `docs/E2E.md`; richiede telefoni e account reali |

## 5. Repository e presentazione

| Voce | Stato |
|---|---|
| README coerente con la versione | Corretto: la riga "Latest release" ora indica la versione in `pyproject.toml` (1.4.0) e linka il changelog, non un tag inesistente |
| README italiano sincronizzato | Sì, entrambi linkano le stesse guide |
| Demo video/GIF | **Manca**: richiede la registrazione sullo schermo dell'utente (`docs/WALKTHROUGH.md`); il repo non contiene il file |
| Case study | **Manca** |
| Diagramma architettura | Presente in `docs/` (testo); nessun diagramma immagine aggiornato |
| Screenshot | Presenti `docs/dashboard-preview*.png`; mancano approvazioni e conversazioni |
| Roadmap | Questo documento, sezione 6 |
| CHANGELOG per versione | Sì, con sezione Unreleased |
| Installazione su macchina pulita | **Da provare** (vedi sezione 4) |
| Licenze dipendenze | MIT per il progetto; dipendenze Python minime, Node/OpenClaw esterno. Manca un controllo automatico licenze in CI |
| About GitHub senza Docker | **Azione manuale**: si cambia solo dalle impostazioni del repository (o con l'integrazione GitHub), non dal codice |


## 7. Aggiornamento 24 dicembre 2026 — Nottra, dashboard, accessibilità, confronto

| Voce | Stato | Evidenza |
| --- | --- | --- |
| Brand Nottra e dati personali rimossi | **Sì** | `tests/test_brand.py` (5 test) e `git grep` senza occorrenze di nome, città o email personale nei file pubblici; sito, README e docs puntano a nottra.is-a.dev, github.com/nottra-dev, X e al modulo di contatto ufficiale |
| Guida in italiano semplice nella dashboard | **Sì** | scheda **Guida**: flusso in 4 passaggi, 13 schede "cosa fa / come si usa", 3 regole d'oro; test in `test_dashboard_a11y.py` |
| Accessibilità dashboard (axe-core 4.10.2) | **Sì, misurato** | 0 violazioni su 14 schede a 1440 px, dashboard demo con dati finti; console 0 errori/warning; `prefers-reduced-motion` verificato (animazioni `none`) |
| Reflow e zoom | **Sì, misurato** | 0 overflow orizzontale a 320, 390, 720 (1440 a zoom 200%), 768, 1440 px su tutte le 14 schede; tabelle larghe dentro contenitori scorrevoli raggiungibili da tastiera |
| Test, lint, tipi, coverage | **Sì, misurato** | 485 test unitari verdi; ruff e mypy puliti; coverage 86% (gate 86%) |
| Confronto con ManyChat, WATI, Twilio | **Sì** | [`docs/COMPARISON.md`](COMPARISON.md) in italiano e inglese, con fonti ufficiali, numeri misurati e voci "non misurato" |
| Documentazione bilingue | **Parziale** | README e README.it completi; Cloud API in italiano e inglese; le altre guide restano in italiano |
| Email professionale Nottra | **No, per scelta** | Nottra non pubblica indirizzi email: il canale ufficiale è il modulo di contatto. Un indirizzo dedicato (es. dominio Nottra) richiede che il titolare lo attivi |
| Prova reale Cloud API su numero Meta e TLS | **Da provare** | Richiede credenziali e dominio dell'utente; non eseguibile in sandbox |
| Misure di carico, latenza e costo reale | **Da provare / non misurato** | Servono traffico reale e account Meta |

## 6. Prossimi passi, in ordine di rischio

1. **Chiudere la transizione webhook**: la doppia firma è già attiva. Dopo 30 giorni
   (o quando i riceventi verificano `X-Gina-Timestamp` + `X-Gina-Signature-V2`), eseguire
   `python3 webhooks.py --legacy off --id N` su ogni endpoint: da quel momento viaggia solo
   la firma con timestamp e `verify(..., allow_legacy=False)` rifiuta la vecchia.
2. **Test di prompt injection** con un corpus di 10–15 attacchi in CI: è l'unica difesa
   verificabile senza account.
3. **Ricerca conversazioni in dashboard**: full-text su numero, nome, data e testo, con
   endpoint già autorizzato; riusa `memory.search`.
4. **Prenotazioni complete**: modifica e annullamento evento con la stessa coda di
   approvazione della creazione.
5. **Multi-business**: il cambio più grande; richiede `business_id` in config, memoria,
   audit e dashboard. Da pianificare, non improvvisare.
6. **Cloud API WhatsApp**: valutazione separata, con costi e verifica di business Meta.
