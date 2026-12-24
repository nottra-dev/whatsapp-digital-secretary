# Gina vs ManyChat, WATI e Twilio — confronto funzione per funzione

> **English version below** · versione italiana sotto.

Data della verifica: **24 dicembre 2026**. Le informazioni su ManyChat, WATI e Twilio
vengono dalle pagine ufficiali dei fornitori (link in fondo) e sono state lette a
dicembre 2026; listini e funzioni possono cambiare. I numeri di Gina sono **misurati**
in questo repository con i comandi indicati. Ogni voce senza misura è marcata
**non misurato**.

## Numeri misurati di Gina (questo repository)

| Misura | Valore | Come è stata ottenuta |
| --- | --- | --- |
| Test unitari | **484 verdi** | `python -m unittest discover -s tests` |
| Copertura del codice | **86%** (soglia 86%) | `bash scripts/coverage.sh` |
| Lint e tipi | **0 errori** (ruff, mypy) | `ruff check .`, `mypy` in CI |
| Violazioni axe (WCAG) | **0** su 14 schede | axe-core 4.10.2 sulla dashboard demo, viewport 1440 px |
| Overflow orizzontale | **0** su 14 schede | 320, 390, 720 (1440 a zoom 200%), 768, 1440 px |
| Errori/warning in console | **0** | Playwright, dashboard demo |
| Invii ai clienti senza approvazione | **0** per progetto | coda di approvazione + test `test_approval_flow.py`, `test_dashboard_gina.py` |
| Costo del software | **€0** | licenza MIT, nessun abbonamento |
| Costo WhatsApp Cloud API (Meta) | **€0** fino a 1.000 conversazioni di servizio/mese per numero, poi **€0,0248** ciascuna in Italia | documentazione Meta, prezzi verificati a novembre 2026 (`docs/CLOUD_API.md`) |

## Funzione per funzione

Legenda: **Sì** = documentato dal fornitore o misurato qui · **Parziale** = solo una
parte · **No** = non trovato · **Non misurato** = nessun dato comparabile.

| Funzione | Gina (questo progetto) | ManyChat | WATI | Twilio (WhatsApp API) |
| --- | --- | --- | --- | --- |
| Canale WhatsApp ufficiale (Cloud API) | **Sì**: `wa_cloud.py` + `wa_server.py`; prova su numero reale **non ancora eseguita** | **Sì**: piattaforma WhatsApp Business ufficiale | **Sì**: Business Partner / BSP su Cloud API | **Sì**: API WhatsApp ufficiale |
| Canale alternativo self-hosted | **Sì**: WhatsApp Web via OpenClaw, con guardia anti-raffica | **No** | **No** | **No** |
| Codice open source e self-hosting | **Sì**: MIT, gira sul tuo computer, senza Docker | **No**: SaaS | **No**: ospitato (hosting dedicato a listino, non self-hosting) | **No**: API ospitata; l'applicazione la costruisci tu |
| Costo del software | **€0** per sempre (MIT) | Free $0 ma **senza WhatsApp**: serve **Pro $39/mese** ($29/mese con fatturazione annuale), 2.500 contatti attivi/mese | **Nessun piano gratuito permanente**: prova 7 giorni; **Growth $64/mese** con fatturazione trimestrale | **Pay-as-you-go**: **$0,005** per messaggio in entrata o in uscita, più le tariffe Meta |
| Costo dei messaggi WhatsApp | Uguale a Meta: 1.000 conversazioni di servizio gratis/mese per numero, poi €0,0248 (Italia) | Aggiuntivo: tariffe Meta pubblicate da ManyChat (es. Italia: service $0,0300, utility $0,0345, marketing $0,0914) | Aggiuntivo: tariffe Meta + quota del fornitore, **non misurato** | Aggiuntivo: tariffe Meta variabili per categoria e Paese |
| Risposte AI con dati reali dell'attività | **Sì**: servizi, orari, prezzi in `config.json`; nessun prezzo inventato | **Parziale**: automazioni con AI; copertura su WhatsApp **non verificata** | **Sì**: agente AI Astra, con handoff umano | **No**: nessun chatbot incluso, va costruito |
| Memoria per cliente | **Sì**: cifrata a riposo (AES-256-GCM), fatti e transcript redatti | **Non misurato** | **Non misurato** | **No**: da costruire |
| Preventivi in PDF generati dal server | **Sì**: PDF A4 con voci, sconto, IVA e totali ricalcolati | **No** trovato | Invia PDF/documenti; generazione preventivi nativa **non trovata** | Supporto media/PDF; generazione **non inclusa** |
| Email e appuntamenti con approvazione umana | **Sì**: coda Approvazioni; Gmail e Calendar solo dopo il via libera | **No** trovato (approvazione interna di flussi **non verificata**) | Invio documenti e promemoria via workflow; approvazione interna **non verificata** | **No**: da costruire |
| Approvazione prima di ogni invio automatico | **Sì**, per progetto | **No**: automazioni e broadcast partono da soli | **No**: automazioni e broadcast partono da soli | **No**: l'API invia quando la chiami |
| Editor visuale no-code (flussi, bottoni, menu) | **No** | **Sì** | **Sì** | **No** |
| Broadcast e campagne con template approvati | **No** (i template proattivi sono nella roadmap) | **Sì** | **Sì**: 15.000 broadcast/mese incluso in Growth | Supporto template; campagne **da costruire** |
| Inbox condivisa per più operatori | **Parziale**: ruoli viewer/operator/admin e presa in carico, una sola attività | **Sì**: inbox di squadra con assegnazioni | **Sì**: inbox condivisa con assegnazione | **No**: da costruire |
| CRM integrato | **Parziale**: lead, contatti, storico e memoria cliente | Integrazioni/API, CRM nativo completo **non verificato** | **Sì**: funzioni CRM e integrazioni | **No** |
| Calendario e prenotazioni nativi | **Parziale**: richiesta appuntamento con approvazione; niente slot liberi automatici | **Non misurato** | Promemoria appuntamenti con n8n + Fogli Google, calendario nativo **non verificato** | **No**: da costruire |
| Statistiche e KPI | **Sì**: lead, conversazioni, preventivi, conversione, uso AI | **Sì** | **Sì** | **Non misurato** (dipende dall'app che costruisci) |
| Multi-business in una installazione | **No**: una installazione = una attività | **Sì** | **Sì** | **Sì** (più account) |
| Lingue dell'interfaccia | **Italiano e inglese** | Interfaccia italiana e AI in più lingue: **non verificato** | Astra dichiara 30+ lingue; interfaccia italiana **non verificata** | **Non applicabile** (API) |
| Scelta del provider AI | **Sì**: Gemini principale, Groq di riserva, chiavi tue | Provider elencati (OpenAI, Microsoft); scelta libera **non trovata** | Crediti AI mensili; BYOA per piani enterprise | **No**: l'app la costruisci tu |
| Dati dei clienti sotto il tuo controllo | **Sì**: tutto sul tuo disco; backup cifrati | SaaS, export UE in formati aperti | SaaS; DPA fornitore | Dichiara che i dati sono tuoi; dati ospitati da Twilio/Meta |
| Supporto e SLA | **No**: community e GitHub | Supporto SaaS a pagamento | Supporto SaaS a pagamento | Supporto Twilio a pagamento |
| App mobile | **No**: dashboard web locale | **Sì** (inbox mobile) | **Sì** | **No** (API) |
| Throughput dichiarato | **Non misurato** | **Non misurato** | **Non misurato** | **80 messaggi/s** per sender (fino a 400 su richiesta) |
| Costo di avvio per l'attività | **€0** di software + costo di Meta | **$39/mese** minimo per usare WhatsApp | **$64/mese** (trimestrale) dopo 7 giorni di prova | **$0,005 per messaggio** + Meta |

## Dove vinciamo, con un numero

- **Costo ricorrente del software: €0 contro $39/mese (ManyChat Pro) e $64/mese (WATI
  Growth).** Su 12 mesi: €0 contro $468 / $348 (ManyChat) e $768 (WATI), tasse escluse.
  I costi dei messaggi Meta restano uguali o simili in tutti i casi.
- **Approvazione umana prima di ogni invio: 0 messaggi, email o eventi partono da
  soli.** È un vincolo del codice, coperto dai test, non un'impostazione che si può
  dimenticare. ManyChat, WATI e Twilio inviano appena l'automazione o la chiamata API
  scatta.
- **Dati: 100% sul computer del titolare**, memoria cifrata a riposo, dashboard solo su
  localhost. Gli altri tre sono servizi in cloud.
- **Qualità verificabile: 484 test verdi e 86% di copertura**, più 0 violazioni axe su
  14 schede della dashboard. I numeri degli altri prodotti non sono misurati qui.

## Dove perdiamo

- **Nessun editor visuale no-code**: ManyChat e WATI costruiscono flussi con trascinamento;
  Gina si configura da file e da riga di comando.
- **Nessuna campagna broadcast con template dalla dashboard**: WATI ne include 15.000 al
  mese in Growth; Gina non invia template proattivi (roadmap).
- **Una sola attività per installazione**: ManyChat, WATI e Twilio gestiscono più account
  o business. In Gina serve una seconda installazione.
- **Inbox di squadra e app mobile**: ManyChat e WATI hanno inbox condivisa e app; Gina ha
  ruoli e presa in carico, ma una sola interfaccia web locale.
- **Nessun supporto con SLA né hosting gestito**: Twilio dichiara 80 messaggi/s per
  sender; per Gina il throughput reale **non è misurato**.
- **Canali e funzioni mancanti**: vocali/trascrizione, media in ingresso archiviati,
  accettazione online dei preventivi, CRM a pipeline, promemoria appuntamenti con slot
  liberi, ricerca full-text in dashboard.
- **Installazione più impegnativa**: serve un computer Linux/WSL2, Python 3.11+, Node.js 22
  e OpenClaw; i SaaS richiedono solo un account.

## Non misurato

- Prova end-to-end di Gina con numero Meta reale e certificato TLS: **non eseguita**
  (servono le credenziali del titolare).
- Latenza, tasso di consegna e throughput di Gina sotto carico reale (10 conversazioni
  contemporanee, 50 messaggi in fila): **non misurati**.
- Costo mensile reale per un volume di messaggi concreto: **non misurato** (dipende dal
  traffico e dalla categoria Meta).
- Accessibilità, Lighthouse e UX misurati sui prodotti concorrenti: **non misurati**.
- Copertura dell'italiano nell'interfaccia e nell'AI di ManyChat e WATI, prevalenza di
  funzioni CRM, approvazioni interne: **non verificate** dalle fonti consultate.
- Risparmio di tempo o aumento di conversione rispetto ai concorrenti: **non misurato**
  (servirebbero dati reali di un'attività).

## Fonti (lette a dicembre 2026)

- ManyChat — piani: <https://help.manychat.com/en/articles/17742215-manychat-subscription-how-to-choose-the-right-one-for-you> · piano Pro: <https://help.manychat.com/en/articles/17742197-pro-plan> · prezzi WhatsApp: <https://help.manychat.com/en/articles/17742132-whatsapp-pricing-guide> · connessione WhatsApp: <https://help.manychat.com/en/articles/17742088-how-to-connect-whatsapp-to-manychat-choosing-the-best-method> · broadcast: <https://help.manychat.com/en/articles/17742170-broadcasting-in-whatsapp> · inbox: <https://help.manychat.com/en/articles/17742012-manychat-inbox> · sicurezza: <https://manychat.com/security>
- WATI — prezzi (1 dic 2026): <https://www.wati.io/pricing> · API/Cloud API: <https://www.wati.io/developer/whatsapp-api> · agente AI Astra: <https://www.wati.io/ai-support-agent> · invio PDF: <https://support.wati.io/en/articles/11463469-how-to-send-images-or-pdfs-using-wati-template-messages> · hosting: <https://support.wati.io/en/articles/11463219-wati-security-overview-data-protection-backups-and-hosting> · DPA: <https://www.wati.io/dpa>
- Twilio — prezzi WhatsApp: <https://www.twilio.com/whatsapp/pricing> · API: <https://www.twilio.com/docs/whatsapp/api> · funzioni messaggi: <https://www.twilio.com/docs/whatsapp/message-features> · limiti: <https://www.twilio.com/docs/whatsapp/best-practices-and-faqs> · termini: <https://www.twilio.com/en-us/legal/tos>
- Gina — prezzi Meta Cloud API e limiti: [`docs/CLOUD_API.md`](CLOUD_API.md); misure interne: questo repository.

---

# English version

Verification date: **24 December 2026**. ManyChat, WATI and Twilio facts come from the
vendors' official pages (links below), read in December 2026; prices and features can
change. Gina's numbers are **measured** in this repository with the listed commands.
Any item without a measurement is marked **not measured**.

## Measured numbers for Gina (this repository)

| Measure | Value | How it was obtained |
| --- | --- | --- |
| Unit tests | **484 passing** | `python -m unittest discover -s tests` |
| Code coverage | **86%** (gate 86%) | `bash scripts/coverage.sh` |
| Lint and types | **0 errors** (ruff, mypy) | `ruff check .`, `mypy` in CI |
| Axe (WCAG) violations | **0** across 14 tabs | axe-core 4.10.2 on the demo dashboard, 1440 px viewport |
| Horizontal overflow | **0** across 14 tabs | 320, 390, 720 (1440 at 200% zoom), 768, 1440 px |
| Console errors/warnings | **0** | Playwright, demo dashboard |
| Customer sends without approval | **0** by design | approval queue + `test_approval_flow.py`, `test_dashboard_gina.py` |
| Software cost | **€0** | MIT licence, no subscription |
| Meta WhatsApp Cloud API cost | **€0** up to 1,000 service conversations/month per number, then **€0.0248** each in Italy | Meta documentation, prices checked November 2026 (`docs/CLOUD_API.en.md`) |

## Feature by feature

Legend: **Yes** = documented by the vendor or measured here · **Partial** = only part ·
**No** = not found · **Not measured** = no comparable data.

| Feature | Gina (this project) | ManyChat | WATI | Twilio (WhatsApp API) |
| --- | --- | --- | --- | --- |
| Official WhatsApp channel (Cloud API) | **Yes**: `wa_cloud.py` + `wa_server.py`; real-number test **not run yet** | **Yes**: official WhatsApp Business Platform | **Yes**: Business Partner / BSP on Cloud API | **Yes**: official WhatsApp API |
| Self-hosted fallback channel | **Yes**: WhatsApp Web via OpenClaw with burst guard | **No** | **No** | **No** |
| Open-source code and self-hosting | **Yes**: MIT, runs on your computer, no Docker | **No**: SaaS | **No**: hosted (dedicated hosting listed, not self-hosting) | **No**: hosted API; you build the app |
| Software cost | **€0** forever (MIT) | Free $0 **without WhatsApp**: **Pro $39/month** ($29/month annual), 2,500 active contacts/month | **No permanent free tier**: 7-day trial; **Growth $64/month** billed quarterly | **Pay-as-you-go**: **$0.005** per inbound or outbound message, plus Meta fees |
| WhatsApp message cost | Same as Meta: 1,000 free service conversations/month per number, then €0.0248 (Italy) | Extra: Meta rates published by ManyChat (Italy: service $0.0300, utility $0.0345, marketing $0.0914) | Extra: Meta rates plus vendor margin, **not measured** | Extra: Meta rates varying by category and country |
| AI replies using real business data | **Yes**: services, hours, prices in `config.json`; no invented prices | **Partial**: AI-powered automations; WhatsApp coverage **not verified** | **Yes**: Astra AI agent with human handoff | **No**: no bundled chatbot, build your own |
| Per-customer memory | **Yes**: encrypted at rest (AES-256-GCM), facts and redacted transcript | **Not measured** | **Not measured** | **No**: build your own |
| Server-generated PDF quotes | **Yes**: A4 PDF with items, discount, VAT and totals recalculated | **No** found | Sends PDFs/documents; native quote generation **not found** | Media/PDF support; generation **not included** |
| Email and calendar with human approval | **Yes**: Approvals queue; Gmail and Calendar only after approval | **No** found (internal flow approval **not verified**) | Documents and reminders via workflows; internal approval **not verified** | **No**: build your own |
| Approval before every automatic send | **Yes**, by design | **No**: automations and broadcasts run on their own | **No**: automations and broadcasts run on their own | **No**: the API sends when called |
| No-code visual flow builder | **No** | **Yes** | **Yes** | **No** |
| Broadcast campaigns with approved templates | **No** (proactive templates are on the roadmap) | **Yes** | **Yes**: 15,000 broadcasts/month included in Growth | Template support; campaigns **to build** |
| Shared team inbox | **Partial**: viewer/operator/admin roles and takeover, one business | **Yes**: team inbox with assignments | **Yes**: shared inbox with routing | **No**: build your own |
| Built-in CRM | **Partial**: leads, contacts, history and customer memory | Integrations/API; full native CRM **not verified** | **Yes**: CRM features and integrations | **No** |
| Native calendar and booking | **Partial**: appointment request with approval; no automatic free slots | **Not measured** | Appointment reminders via n8n + Google Sheets; native calendar **not verified** | **No**: build your own |
| Analytics and KPIs | **Yes**: leads, conversations, quotes, conversion, AI usage | **Yes** | **Yes** | **Not measured** (depends on your app) |
| Multi-business in one install | **No**: one install = one business | **Yes** | **Yes** | **Yes** (multiple accounts) |
| Interface languages | **Italian and English** | Italian UI and multilingual AI: **not verified** | Astra claims 30+ languages; Italian UI **not verified** | **Not applicable** (API) |
| AI provider choice | **Yes**: Gemini primary, Groq fallback, your own keys | Providers listed (OpenAI, Microsoft); free model choice **not found** | Monthly AI credits; BYOA for enterprise plans | **No**: you build the app |
| Customer data under your control | **Yes**: all on your disk; encrypted backups | SaaS, EU export in open formats | SaaS; vendor DPA | Says data is yours; data hosted by Twilio/Meta |
| Support and SLA | **No**: community and GitHub | Paid SaaS support | Paid SaaS support | Paid Twilio support |
| Mobile app | **No**: local web dashboard | **Yes** (mobile inbox) | **Yes** | **No** (API) |
| Stated throughput | **Not measured** | **Not measured** | **Not measured** | **80 messages/s** per sender (up to 400 on request) |
| Starting cost for a business | **€0** software + Meta fees | **$39/month** minimum to use WhatsApp | **$64/month** (quarterly) after 7-day trial | **$0.005 per message** + Meta |

## Where we win, with a number

- **Recurring software cost: €0 vs $39/month (ManyChat Pro) and $64/month (WATI
  Growth).** Over 12 months: €0 vs $468 / $348 (ManyChat) and $768 (WATI), taxes
  excluded. Meta message fees remain the same or similar in all cases.
- **Human approval before every send: 0 messages, emails or events leave on their own.**
  It is a code constraint covered by tests, not a setting you can forget. ManyChat, WATI
  and Twilio send as soon as the automation or API call fires.
- **Data: 100% on the owner's computer**, memory encrypted at rest, dashboard on
  localhost only. The other three are cloud services.
- **Verifiable quality: 484 passing tests and 86% coverage**, plus 0 axe violations
  across 14 dashboard tabs. The other products' numbers are not measured here.

## Where we lose

- **No no-code visual builder**: ManyChat and WATI build flows by drag and drop; Gina is
  configured by files and command line.
- **No template broadcast campaigns from the dashboard**: WATI includes 15,000 per month
  in Growth; Gina does not send proactive templates yet (roadmap).
- **One business per install**: ManyChat, WATI and Twilio manage several accounts or
  businesses. Gina needs a second install.
- **Team inbox and mobile app**: ManyChat and WATI have shared inboxes and apps; Gina has
  roles and takeover, but one local web interface.
- **No SLA support or managed hosting**: Twilio states 80 messages/s per sender; Gina's
  real throughput is **not measured**.
- **Missing channels and features**: voice/transcription, archived inbound media, online
  quote acceptance, pipeline CRM, appointment reminders with free slots, dashboard
  full-text search.
- **Heavier installation**: needs a Linux/WSL2 computer, Python 3.11+, Node.js 22 and
  OpenClaw; SaaS tools need only an account.

## Not measured

- Gina end-to-end run on a real Meta number with a TLS certificate: **not run** (needs
  the owner's credentials).
- Gina latency, delivery rate and throughput under real load (10 concurrent chats, 50
  queued messages): **not measured**.
- Real monthly cost for a concrete message volume: **not measured** (depends on traffic
  and Meta category).
- Accessibility, Lighthouse and UX measured on the competitors: **not measured**.
- Italian coverage in ManyChat and WATI UI/AI, depth of CRM features, internal
  approvals: **not verified** from the sources read.
- Time saved or conversion uplift versus competitors: **not measured** (would need real
  business data).

## Sources (read in December 2026)

- ManyChat — plans: <https://help.manychat.com/en/articles/17742215-manychat-subscription-how-to-choose-the-right-one-for-you> · Pro plan: <https://help.manychat.com/en/articles/17742197-pro-plan> · WhatsApp pricing: <https://help.manychat.com/en/articles/17742132-whatsapp-pricing-guide> · WhatsApp connection: <https://help.manychat.com/en/articles/17742088-how-to-connect-whatsapp-to-manychat-choosing-the-best-method> · broadcasts: <https://help.manychat.com/en/articles/17742170-broadcasting-in-whatsapp> · inbox: <https://help.manychat.com/en/articles/17742012-manychat-inbox> · security: <https://manychat.com/security>
- WATI — pricing (1 Dec 2026): <https://www.wati.io/pricing> · API/Cloud API: <https://www.wati.io/developer/whatsapp-api> · Astra AI agent: <https://www.wati.io/ai-support-agent> · sending PDFs: <https://support.wati.io/en/articles/11463469-how-to-send-images-or-pdfs-using-wati-template-messages> · hosting: <https://support.wati.io/en/articles/11463219-wati-security-overview-data-protection-backups-and-hosting> · DPA: <https://www.wati.io/dpa>
- Twilio — WhatsApp pricing: <https://www.twilio.com/whatsapp/pricing> · API: <https://www.twilio.com/docs/whatsapp/api> · message features: <https://www.twilio.com/docs/whatsapp/message-features> · limits: <https://www.twilio.com/docs/whatsapp/best-practices-and-faqs> · terms: <https://www.twilio.com/en-us/legal/tos>
- Gina — Meta Cloud API prices and limits: [`docs/CLOUD_API.en.md`](CLOUD_API.en.md); internal measurements: this repository.
