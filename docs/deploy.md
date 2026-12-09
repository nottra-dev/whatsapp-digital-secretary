# Deploy

Il progetto ha **due deploy separati**. Non vanno confusi: il sito pubblico è statico e vive su Vercel; la segreteria (bot WhatsApp, dashboard, PDF) gira su una macchina sempre accesa.

| Cosa | Dove | Come |
|---|---|---|
| Sito pubblico | Vercel — <https://gina-secretary.vercel.app> | push su `main` → build statica |
| Segreteria + dashboard | un computer sempre acceso | [docs/ALWAYS_ON.md](ALWAYS_ON.md) |

## 1. Sito pubblico (Vercel)

Il file [`vercel.json`](../vercel.json) descrive tutto il deploy:

| Campo | Valore | Perché |
|---|---|---|
| `buildCommand` | `python3 site_build.py --config site/config.json --out public` | genera il sito statico da `site/` |
| `outputDirectory` | `public` | cartella pubblicata |
| `installCommand` | `echo "static site: no dependencies"` | nessun pacchetto da installare |
| `git.deploymentEnabled.main` | `true` | il deploy parte solo da `main` |

Lo stesso file imposta gli header di sicurezza (CSP, HSTS, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`) e la cache lunga per `/assets/*`.

### Build e controllo in locale

```bash
python3 site_build.py --config site/config.json --out site/dist
python3 seo_audit.py --dir site/dist
```

`site_build.py` si rifiuta di pubblicare un ID Analytics o di verifica finto o malformato; `seo_audit.py` è il gate che blocca canonical, sitemap o JSON-LD rotti. I comandi completi e le variabili di `site/config.json` sono in [docs/WEBSITE.md](WEBSITE.md).

### Test

```bash
py -3 -m unittest discover -s tests -p "test_site.py" -q
```

Ultima esecuzione: 29 test, tutti OK (build del sito + audit SEO inclusi).

### Cosa non pubblicare

`dashboard_token`, `google_bridge.json`, sessioni WhatsApp, database e `.env` non entrano mai nel repository né nel sito. La dashboard privata non viene generata in `public/`. La scansione dei segreti prima di un push è in [docs/PUBLISHING.md](PUBLISHING.md).

## 2. Segreteria sempre online

Il bot non è un servizio statico: ha bisogno di un processo vivo, di un browser per WhatsApp e di un disco che conservi sessioni e database.

- Strade gratuite verificate e limiti reali: [docs/ALWAYS_ON.md](ALWAYS_ON.md).
- Accesso da fuori casa (tunnel, token, 2FA): [docs/REMOTE_ACCESS.md](REMOTE_ACCESS.md).
- Installazione su Windows con WSL: [docs/WSL.md](WSL.md).

## 3. Dominio

Il sito risponde su `gina-secretary.vercel.app`. Il dominio `gina.is-a.dev` è in richiesta: canonical, sitemap e `robots.txt` si cambiano **solo** quando il dominio risolve davvero, altrimenti si indica ai motori un indirizzo morto.

## 4. Release

Le release GitHub si preparano da `CHANGELOG.md`: `main` tiene le modifiche sotto `## [Unreleased]`, la release si tagga con il numero di versione. Ultima release pubblicata: v1.4.0 (28 novembre 2026). Procedura completa: [docs/PUBLISHING.md](PUBLISHING.md).
