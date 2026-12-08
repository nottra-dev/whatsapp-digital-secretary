# Architettura di Gina

Segreteria digitale per WhatsApp: risponde con i dati reali dell'attività,
prepara preventivi e appuntamenti e **non invia nulla senza approvazione**.

## Due processi, una macchina

```text
WhatsApp
   │  (sessione del client web ufficiale)
   ▼
OpenClaw gateway — Node.js, servizio systemd utente
   ├─ sessione e contesto per cliente
   ├─ pool di modelli: Gemini primario, Groq di riserva (router.py)
   ├─ secretary-guard: deduplica dei burst e pulizia degli errori tecnici
   └─ strumenti MCP di approvazione (email, calendario, preventivo PDF)
   │
   ▼
Dashboard locale — Python, 127.0.0.1:8787
   ├─ coda di approvazione → Gmail / Google Calendar
   ├─ lead, avvisi, audit, pool di chiavi
   └─ watchdog, monitor, digest
```

Non esiste un servizio cloud che vede i dati dei clienti: gateway e dashboard
girano sulla stessa macchina, e la dashboard ascolta solo su loopback (l'accesso
da fuori passa da Tailscale/SSH, vedi `docs/REMOTE_ACCESS.md`).

## Moduli Python e cosa fanno

| Modulo | Responsabilità |
|---|---|
| `config.py` | Legge `config.json` e valida i campi; niente segreti nel repository |
| `channels.py` | Contratto di invio con tre implementazioni: OpenClaw, WhatsApp Cloud API, Telegram |
| `router.py` | Sceglie il modello in base a latenza, carico e salute dei provider |
| `memory.py` | Contesto per contatto in `memory/contacts/`, scrittura atomica, `forget()` per il diritto all'oblio |
| `contacts.py` · `conversations.py` | Anagrafica contatti e transcript redatti |
| `quotas.py` | Limiti di utilizzo e finestre di invio |
| `gateway_policy.py` | Regole su cosa il gateway può fare senza approvazione |
| `prompt_firewall.py` | Difesa da prompt injection nei messaggi in arrivo |
| `outbound_queue.py` · `outbound_safety.py` | Coda di uscita e controlli prima dell'invio |
| `approval_mcp.py` · `approval_store.py` · `approval_setup.py` | Strumenti MCP e stato delle approvazioni |
| `quote_pdf.py` · `pdf_scan.py` | Preventivi PDF reali e controllo dei PDF ricevuti |
| `email_template.py` | Testi delle email al titolare |
| `gdpr.py` | Export e cancellazione dei dati per contatto |
| `backup.py` | Backup cifrati; il ripristino passo-passo è in `docs/DISASTER_RECOVERY.md` |
| `doctor.py` · `healthcheck.py` · `production_check.py` | Diagnostica prima e dopo l'installazione |
| `monitor.py` · `watchdog.py` · `digest.py` | Sorveglianza dei processi, avvisi e riepilogo giornaliero |
| `dashboard.py` + `dashboard.html` | Interfaccia locale delle approvazioni |
| `site_build.py` + `site/` | Sito pubblico statico del progetto |

## Flusso di un messaggio

```text
Messaggio WhatsApp
   │
   ▼
prompt_firewall  → scarta istruzioni sospette
   │
   ▼
router  → sceglie modello e provider sano
   │
   ▼
risposta costruita sui dati dell'attività (config.json, knowledge.json)
   │
   ├─ domanda semplice  → invio diretto (channels.py)
   └─ azione sensibile  → coda di approvazione
                              │
                              ▼
                        dashboard: approva / modifica / rifiuta
                              │
                              ▼
                        email, calendario o preventivo PDF
```

Ogni azione verso l'esterno lascia una traccia verificabile: chi l'ha chiesta,
cosa è stato inviato e quando.

## Dati e privacy

- Il contesto per cliente sta in `memory/contacts/`, un file per contatto, con
  dimensione limitata e transcript redatti prima del salvataggio.
- `forget()` cancella tutto per un contatto; `gdpr.py` produce l'export.
- Le chiavi stanno in `secrets.env` (non versionato) e nei file di configurazione
  locali, mai nel repository.
- Il sito pubblico in `site/` non contiene dati dei clienti: è vetrina e
  documentazione.

## Scelte e compromessi

| Scelta | Perché | Alternativa scartata |
|---|---|---|
| Girare sulla macchina del titolare | I dati dei clienti non escono di casa | SaaS multi-tenant: costi e responsabilità GDPR |
| Approvazione obbligatoria | Un messaggio sbagliato a un cliente costa più di un click | Invio automatico: rischio non accettabile |
| Canali sostituibili (`channels.py`) | Se OpenClaw si rompe, si può inviare da WhatsApp Cloud o Telegram | Un solo canale: il bot diventa muto |
| Memoria su file per contatto | Semplicità, backup e cancellazione puntuali | Database: un servizio in più da gestire |
| Dashboard su loopback | Nessuna porta esposta a Internet | Dashboard pubblica: superficie d'attacco inutile |

## Debito tecnico noto

- Serve Linux o WSL2 con systemd utente: niente Docker, e su Windows native non
  gira (vedi `docs/WSL.md`).
- Il gateway OpenClaw è una dipendenza esterna: la versione installata è quella
  che determina il comportamento, e va aggiornata con cautela.
- La qualità della risposta dipende dai modelli configurati; il router evita il
  provider malato, non migliora un prompt scritto male.
