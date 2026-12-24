#!/usr/bin/env python3
"""Configurazione condivisa della segreteria digitale.

Tutto ciò che riguarda l'attività vive in un unico file JSON:
`~/.config/digital-secretary/config.json` (percorso sovrascrivibile con
`SECRETARY_CONFIG`). Le variabili d'ambiente hanno precedenza sui valori
salvati, così i segreti possono restare fuori dal file di configurazione.
"""
from __future__ import annotations

import glob
import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

DEFAULT_CONFIG_PATH = Path(
    os.environ.get("SECRETARY_CONFIG", str(Path.home() / ".config" / "digital-secretary" / "config.json"))
).expanduser()
BASE = Path(os.environ.get("SECRETARY_BASE", str(Path.home() / ".openclaw" / "secretary"))).expanduser()
OPENCLAW_CONFIG = Path(os.environ.get("OPENCLAW_CONFIG", str(Path.home() / ".openclaw" / "openclaw.json"))).expanduser()

DEFAULTS: dict[str, object] = {
    "business_name": "Nome Attività",
    "owner_name": "Titolare",
    "bot_name": "Gina",
    "owner_number": "",
    "google_account": "",
    "language": "it",
    "timezone": "Europe/Rome",
    "site_url": "",
    "city": "",
    "services": [
        "informazioni su prodotti e servizi",
        "preventivi e disponibilità",
        "prenotazioni e appuntamenti",
    ],
    "hours": "Lun–Ven 9:00–18:00",
    "pricing_note": "I prezzi e le condizioni li conferma il titolare.",
    "dashboard_port": 8787,
    # Su macchine con poca RAM riduce parallellismo e storico in memoria.
    # None = automatico (attivo sotto i 4 GB); True/False = scelta esplicita.
    "low_memory": None,
    "max_concurrent": 3,
    "max_reply_lines": 6,
    "whatsapp_number": "",
    # Preventivi PDF
    "quote_prefix": "PREV",
    "vat_rate": 22,
    "quote_valid_days": 30,
    "payment_terms": "Pagamento: 50% alla conferma, saldo alla consegna.",
    # Promemoria al titolare
    "reminder_cooldown_hours": 12,
    "reminder_min_age_minutes": 30,
}

# Nomi delle credenziali, unica fonte di verità per setup.py, doctor.py,
# secrets.env.example e i trasporti. Il primo nome è quello canonico; gli
# altri restano accettati per compatibilità con installazioni esistenti.
WHATSAPP_SECRETS: dict[str, tuple[str, ...]] = {
    "token": ("WHATSAPP_CLOUD_TOKEN", "WHATSAPP_TOKEN"),
    "phone_id": ("WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_PHONE_ID"),
    "app_secret": ("WHATSAPP_APP_SECRET",),
    "verify_token": ("WHATSAPP_VERIFY_TOKEN",),
    "waba_id": ("WHATSAPP_WABA_ID",),
}
WHATSAPP_REQUIRED = ("token", "phone_id", "app_secret", "verify_token")
TELEGRAM_SECRETS = ("TELEGRAM_BOT_TOKEN", "TELEGRAM_OWNER_CHAT_ID")


def whatsapp_secret_names(required_only: bool = False) -> list[str]:
    """Nomi canonici da scrivere nei template e controllare in doctor."""
    fields = WHATSAPP_REQUIRED if required_only else tuple(WHATSAPP_SECRETS)
    return [WHATSAPP_SECRETS[field][0] for field in fields]


_ENV_KEYS = {
    "business_name": "BUSINESS_NAME",
    "owner_name": "OWNER_NAME",
    "bot_name": "BOT_NAME",
    "owner_number": "OWNER_NUMBER",
    "google_account": "GOOGLE_ACCOUNT",
    "language": "BOT_LANGUAGE",
    "timezone": "BOT_TIMEZONE",
    "site_url": "SITE_URL",
    "city": "BUSINESS_CITY",
    "hours": "BUSINESS_HOURS",
    "dashboard_port": "DASHBOARD_PORT",
    "quote_prefix": "QUOTE_PREFIX",
    "vat_rate": "VAT_RATE",
    "quote_valid_days": "QUOTE_VALID_DAYS",
    "payment_terms": "PAYMENT_TERMS",
}


def _read_file() -> dict:
    try:
        raw = DEFAULT_CONFIG_PATH.read_text(encoding="utf-8")
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception as exc:  # malformed config: fail loudly, don't invent data
        raise SystemExit(f"Configurazione non valida ({DEFAULT_CONFIG_PATH}): {exc}") from exc


def load() -> dict:
    data = dict(DEFAULTS)
    data.update(_read_file())
    for key, env in _ENV_KEYS.items():
        value = os.environ.get(env)
        if value:
            data[key] = value
    try:
        data["dashboard_port"] = int(data.get("dashboard_port") or 8787)
    except (TypeError, ValueError):
        data["dashboard_port"] = 8787
    # Riusa il file già letto: nessuna seconda I/O e nessuna ricorsione.
    if _low_memory_from(data):
        try:
            data["max_concurrent"] = max(1, min(int(data.get("max_concurrent") or 3), 2))
        except (TypeError, ValueError):
            data["max_concurrent"] = 2
    if not str(data.get("owner_number") or "").strip():
        data["owner_number"] = ""
    return data


def total_ram_mb(path: str = "/proc/meminfo") -> int:
    """RAM totale in MB da /proc/meminfo; 0 se non leggibile (es. macOS)."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) // 1024
    except Exception:
        return 0
    return 0


def _flag(value: object) -> bool | None:
    """True/False espliciti; None quando il valore è assente o "auto"."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"", "auto"}:
        return None
    return text in {"1", "true", "yes", "si", "on"}


def _auto_low_memory() -> bool:
    total = total_ram_mb()
    return 0 < total < 4096


def _low_memory_from(data: dict) -> bool:
    """Precedenza: variabile d'ambiente, poi config, poi RAM rilevata."""
    env = _flag(os.environ.get("SECRETARY_LOW_MEMORY"))
    if env is not None:
        return env
    explicit = _flag(data.get("low_memory"))
    if explicit is not None:
        return explicit
    return _auto_low_memory()


def low_memory() -> bool:
    """Profilo a basso consumo per macchine con meno di 8 GB di RAM.

    Ordine di precedenza: `SECRETARY_LOW_MEMORY`, poi `low_memory` nel file di
    configurazione (`null`/`"auto"` = decidi tu), poi rilevamento automatico
    sotto i 4 GB. Legge il file una volta sola e non chiama `load()`.
    """
    return _low_memory_from(_read_file())


def get(key: str, default=None):
    value = load().get(key, default)
    return default if value is None else value


def timezone_name() -> str:
    return str(get("timezone", "Europe/Rome"))


def resolve_timezone(name: str | None = None):
    """Restituisce il fuso configurato, con fallback sicuro su Windows.

    Windows non include il database IANA: senza il pacchetto ``tzdata``
    ``ZoneInfo("Europe/Rome")`` fallisce. In quel caso usiamo l'offset locale
    corrente del sistema, così l'app resta operativa; per date future oltre un
    cambio di ora legale installa ``tzdata``. Su Linux il database di sistema è
    presente, quindi una chiave davvero invalida continua a sollevare l'errore
    invece di essere nascosta.
    """
    key = str(name or timezone_name() or "Europe/Rome")
    try:
        return ZoneInfo(key)
    except ZoneInfoNotFoundError:
        if available_timezones():
            raise
        return datetime.now().astimezone().tzinfo or UTC


def wa_link() -> str:
    digits = "".join(ch for ch in str(get("owner_number", "")) if ch.isdigit())
    return f"https://wa.me/{digits}" if digits else ""


def node_bin() -> str:
    env = os.environ.get("OPENCLAW_NODE")
    if env:
        return env
    found = shutil.which("node")
    if found:
        return found
    candidates = sorted(glob.glob(str(Path.home() / ".nvm" / "versions" / "node" / "*" / "bin" / "node")))
    return candidates[-1] if candidates else "/usr/bin/node"


def openclaw_cli() -> str:
    env = os.environ.get("OPENCLAW_CLI")
    if env:
        return env
    candidates = sorted(
        glob.glob(str(Path.home() / ".nvm" / "versions" / "node" / "*" / "lib" / "node_modules" / "openclaw" / "dist" / "index.js"))
    )
    if candidates:
        return candidates[-1]
    for root in ("/usr/local/lib/node_modules", "/usr/lib/node_modules", str(Path.home() / ".npm-global" / "lib" / "node_modules")):
        path = Path(root) / "openclaw" / "dist" / "index.js"
        if path.exists():
            return str(path)
    which = shutil.which("openclaw")
    return which or "openclaw"


def workspace_dir() -> Path:
    return Path(os.environ.get("SECRETARY_WORKSPACE", str(Path.home() / ".openclaw" / "workspace"))).expanduser()


def db_path() -> str:
    return os.environ.get(
        "OPENCLAW_DB",
        str(Path.home() / ".openclaw" / "agents" / "main" / "agent" / "openclaw-agent.sqlite"),
    )


def gog_bin() -> str:
    return os.environ.get("GOG_BIN", str(Path.home() / ".local" / "bin" / "gog"))


def ensure_base() -> Path:
    BASE.mkdir(parents=True, exist_ok=True)
    try:
        BASE.chmod(0o700)
    except OSError:
        pass
    return BASE
