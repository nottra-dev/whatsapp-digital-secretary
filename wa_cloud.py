#!/usr/bin/env python3
"""Trasporto ufficiale WhatsApp Cloud API (Meta).

Questo modulo parla con Meta, non con WhatsApp Web: le credenziali stanno in
`~/.openclaw/secretary/secrets.env` (permessi 600) e non vengono mai stampate.

Cosa copre:

- `handshake()`: risponde alla verifica `GET hub.mode/hub.verify_token/hub.challenge`.
- `verify_signature()`: controlla `X-Hub-Signature-256` sul corpo esatto.
- `parse_webhook()`: estrae messaggi e stati da un payload Meta, senza fidarsi
  della forma (campi mancanti o nuovi non devono rompere la ricezione).
- `Dedupe`: ignora i retry di Meta sullo stesso `wamid` (file 600, atomico).
- `send_text()`: invia via Graph API, spezza a 4.096 caratteri, ritenta su
  429/5xx e traduce gli errori Meta in motivi leggibili (`outside_window`,
  `token_invalid`, ...).

La parte che resta fuori da questo file è deliberatamente il "cervello"
(l'agente OpenClaw) e il server HTTP pubblico: si aggiungono quando ci sono
le credenziali reali, così non si finge un test che non è stato fatto.

Uso:
    python3 wa_cloud.py --check
    python3 wa_cloud.py --send +393331112222 --text "Ciao"
    python3 wa_cloud.py --self-test
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import config

GRAPH_BASE = "https://graph.facebook.com"
GRAPH_VERSION = "v23.0"
MAX_TEXT = 4096
TIMEOUT = 10.0
RETRIES = 2
RETRY_DELAY = 0.5
DEDUPE_LIMIT = 5000
E164 = re.compile(r"^\+?[1-9]\d{7,14}$")

# Nomi accettati, in ordine di precedenza: l'unica fonte di verità è config,
# così setup.py, doctor.py e secrets.env.example non possono divergere.
# Solo i nomi compaiono negli errori, mai i valori.
SECRET_KEYS = config.WHATSAPP_SECRETS
REQUIRED = config.WHATSAPP_REQUIRED

ERROR_REASONS = {
    131047: "outside_window",
    131026: "undeliverable",
    131051: "unsupported_message",
    130429: "rate_limited",
    131048: "rate_limited",
    131056: "pair_rate_limited",
    190: "token_invalid",
    100: "invalid_request",
    368: "temporarily_blocked",
}


def secrets_path(base: Path | None = None) -> Path:
    return Path(base or config.BASE) / "secrets.env"


def _read_env_file(path: Path) -> dict[str, str]:
    """Legge KEY=VALUE senza mai loggare o restituire in stampa i valori."""
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    out: dict[str, str] = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value:
            out[key] = value
    return out


def credentials(base: Path | None = None) -> dict[str, str]:
    """Credenziali Cloud API: ambiente prima, poi `secrets.env`.

    Solleva `ValueError` con i soli **nomi** mancanti: nessun valore, nemmeno
    parziale, finisce in un messaggio d'errore o in un log.
    """
    from_file = _read_env_file(secrets_path(base))
    found: dict[str, str] = {}
    for field, names in SECRET_KEYS.items():
        for name in names:
            value = os.environ.get(name) or from_file.get(name) or ""
            if value:
                found[field] = value
                break
    missing = [SECRET_KEYS[field][0] for field in REQUIRED if not found.get(field)]
    if missing:
        raise ValueError("credenziali WhatsApp Cloud mancanti: " + ", ".join(missing))
    return found


def handshake(params: Mapping[str, list[str] | str], verify_token: str) -> str | None:
    """Restituisce la challenge Meta se il token coincide, altrimenti None."""
    def first(name: str) -> str:
        value = params.get(name)
        if isinstance(value, list):
            return str(value[0]) if value else ""
        return str(value or "")

    mode = first("hub.mode")
    token = first("hub.verify_token")
    challenge = first("hub.challenge")
    if mode != "subscribe" or not verify_token or not challenge:
        return None
    # compare_digest accetta solo ASCII: un token non ASCII è comunque errato,
    # non deve far sollevare TypeError al server.
    if not hmac.compare_digest(token.encode("utf-8"), str(verify_token).encode("utf-8")):
        return None
    return challenge


def verify_signature(body: bytes, header: str | None, app_secret: str) -> bool:
    """Confronto a tempo costante di `X-Hub-Signature-256` sul corpo esatto."""
    if not app_secret or not header:
        return False
    raw = body if isinstance(body, (bytes, bytearray)) else str(body or "").encode("utf-8")
    value = str(header).strip().lower()
    if not value.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        str(app_secret).encode("utf-8"), bytes(raw), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(value, expected)


def _digits(value: object) -> str:
    return "".join(ch for ch in str(value or "") if ch.isdigit())


def _message(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    message_id = str(raw.get("id") or "").strip()
    raw_sender = str(raw.get("from") or "").strip()
    digits = _digits(raw_sender)
    # Meta può identificare il mittente con un numero o con un BSUID opaco
    # ("US.1349…"): in quel caso non va trasformato in un finto telefono.
    is_phone = bool(digits) and raw_sender.lstrip("+").isdigit()
    sender = "+" + digits if is_phone else raw_sender
    if not message_id or not sender:
        return None
    kind = str(raw.get("type") or "unknown")
    item: dict = {
        "id": message_id,
        "from": sender,
        "is_phone": is_phone,
        "type": kind,
        "timestamp": int(raw.get("timestamp") or 0),
        "text": "",
        "media_id": "",
        "filename": "",
        "mime": "",
    }
    if kind == "text":
        item["text"] = str((raw.get("text") or {}).get("body") or "")[:MAX_TEXT]
    elif kind == "button":
        item["text"] = str((raw.get("button") or {}).get("text") or "")[:MAX_TEXT]
    elif kind == "interactive":
        reply = (raw.get("interactive") or {}).get("button_reply") or {}
        if not reply:
            reply = (raw.get("interactive") or {}).get("list_reply") or {}
        item["text"] = str(reply.get("title") or reply.get("id") or "")[:MAX_TEXT]
    elif kind in {"image", "document", "audio", "video", "sticker"}:
        media = raw.get(kind) or {}
        item["media_id"] = str(media.get("id") or "")
        item["filename"] = str(media.get("filename") or "")[:200]
        item["mime"] = str(media.get("mime_type") or "")[:100]
        item["text"] = str(media.get("caption") or "")[:MAX_TEXT]
    return item


def _status(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    status_id = str(raw.get("id") or "").strip()
    state = str(raw.get("status") or "").strip()
    if not status_id or not state:
        return None
    errors = raw.get("errors") or []
    first = errors[0] if isinstance(errors, list) and errors else {}
    return {
        "id": status_id,
        "status": state,
        "recipient": "+" + _digits(raw.get("recipient_id")) if raw.get("recipient_id") else "",
        "timestamp": int(raw.get("timestamp") or 0),
        "code": int((first or {}).get("code") or 0),
        "error": str((first or {}).get("title") or "")[:200],
    }


def parse_webhook(payload: object) -> dict:
    """Estrae `messages` e `statuses`; input inatteso non solleva eccezioni."""
    out: dict[str, list[dict]] = {"messages": [], "statuses": []}
    if not isinstance(payload, dict):
        return out
    entries = payload.get("entry")
    if not isinstance(entries, list):
        return out
    for entry in entries:
        changes = (entry or {}).get("changes") if isinstance(entry, dict) else None
        if not isinstance(changes, list):
            continue
        for change in changes:
            value = (change or {}).get("value") if isinstance(change, dict) else None
            if not isinstance(value, dict):
                continue
            for raw in value.get("messages") or []:
                item = _message(raw)
                if item:
                    out["messages"].append(item)
            for raw in value.get("statuses") or []:
                item = _status(raw)
                if item:
                    out["statuses"].append(item)
    return out


def dedupe_path(base: Path | None = None) -> Path:
    return Path(base or config.BASE) / "wa_cloud_seen.json"


class Dedupe:
    """`wamid` già visti: i retry di Meta non devono produrre doppie risposte."""

    def __init__(self, base: Path | None = None, limit: int = DEDUPE_LIMIT):
        self.path = dedupe_path(base)
        self.limit = max(1, int(limit))
        self._lock = threading.Lock()
        self._seen: set[str] = set()
        self._order: list[str] = []
        self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            data = []
        if isinstance(data, list):
            self._order = [str(item) for item in data if isinstance(item, str)][-self.limit:]
            self._seen = set(self._order)

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(self._order) + "\n", encoding="utf-8")
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def seen(self, key: str) -> bool:
        """True se il `wamid` è già stato registrato (nessuna scrittura)."""
        value = str(key or "").strip()
        if not value:
            return False
        with self._lock:
            return value in self._seen

    def remember(self, key: str) -> None:
        """Registra un `wamid` solo dopo che il messaggio è entrato in coda."""
        value = str(key or "").strip()
        if not value:
            return
        with self._lock:
            if value in self._seen:
                return
            self._seen.add(value)
            self._order.append(value)
            while len(self._order) > self.limit:
                self._seen.discard(self._order.pop(0))
            self._save()

    def first_time(self, key: str) -> bool:
        """True la prima volta, False se il `wamid` è già stato consegnato."""
        value = str(key or "").strip()
        if not value:
            return False
        with self._lock:
            if value in self._seen:
                return False
        self.remember(value)
        return True


def _chunks(text: str, size: int = MAX_TEXT) -> list[str]:
    body = str(text or "").strip()
    if not body:
        return []
    parts: list[str] = []
    while len(body) > size:
        cut = body.rfind("\n", 0, size)
        if cut < size // 2:
            cut = body.rfind(" ", 0, size)
        if cut < size // 2:
            cut = size
        parts.append(body[:cut].rstrip())
        body = body[cut:].lstrip()
    if body:
        parts.append(body)
    return parts


def _post_json(url: str, headers: dict[str, str], payload: dict,
               timeout: float) -> tuple[int, str]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return int(response.status), response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            body = ""
        return int(exc.code), body
    except Exception as exc:
        return 0, str(exc)[:200]


def _error_reason(status: int, body: str) -> tuple[str, int]:
    code = 0
    try:
        parsed = json.loads(body)
        error = parsed.get("error") if isinstance(parsed, dict) else None
        if isinstance(error, dict):
            code = int(error.get("code") or 0)
            message = str(error.get("message") or "")
        else:
            message = ""
    except Exception:
        message = ""
    reason = ERROR_REASONS.get(code, "")
    if not reason:
        if status == 429:
            reason = "rate_limited"
        elif status in {401, 403}:
            reason = "token_invalid"
        elif 500 <= status < 600:
            reason = "server_error"
        elif status == 0:
            reason = "network_error"
        else:
            reason = "invalid_request"
    return (reason, code) if message or code else (reason, 0)


def send_text(
    to: str,
    text: str,
    *,
    token: str = "",
    phone_id: str = "",
    base: Path | None = None,
    base_url: str = GRAPH_BASE,
    version: str = GRAPH_VERSION,
    timeout: float = TIMEOUT,
    retries: int = RETRIES,
    retry_delay: float = RETRY_DELAY,
    transport=None,
) -> dict:
    """Invia un testo (spezzato a 4.096 caratteri) e ritorna l'esito reale."""
    digits = _digits(to)
    if not E164.fullmatch("+" + digits):
        raise ValueError("numero non valido: usa il formato +39…")
    parts = _chunks(text)
    if not parts:
        raise ValueError("scrivi un messaggio")
    # Un numero enorme di parti è quasi sempre un errore del chiamante, non un
    # messaggio: meglio fermarsi prima di martellare la Graph API.
    if len(parts) > 20:
        raise ValueError("messaggio troppo lungo: massimo 20 parti da 4.096 caratteri")
    attempts = max(0, int(retries))
    if not token or not phone_id:
        creds = credentials(base)
        token = token or creds["token"]
        phone_id = phone_id or creds["phone_id"]
    sender = transport or _post_json
    url = f"{base_url.rstrip('/')}/{version}/{phone_id}/messages"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    message_ids: list[str] = []
    for part in parts:
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": digits,
            "type": "text",
            "text": {"preview_url": False, "body": part},
        }
        status, body = 0, ""
        for attempt in range(attempts + 1):
            status, body = sender(url, headers, payload, timeout)
            if 200 <= status < 300:
                break
            if status not in {429, 0} and not 500 <= status < 600:
                break
            if attempt < attempts:
                time.sleep(max(0.0, float(retry_delay)) * (attempt + 1))
        if not 200 <= status < 300:
            reason, code = _error_reason(status, body)
            return {
                "ok": False,
                "to": "+" + digits,
                "sent": len(message_ids),
                "messages": message_ids,
                "status": status,
                "reason": reason,
                "code": code,
                "error": body[:300],
            }
        try:
            data = json.loads(body)
            first = (data.get("messages") or [{}])[0] or {}
            message_ids.append(str(first.get("id") or ""))
        except Exception:
            message_ids.append("")
    return {
        "ok": True,
        "to": "+" + digits,
        "sent": len(message_ids),
        "messages": message_ids,
        "status": 200,
        "reason": "",
        "code": 0,
        "error": "",
    }


def self_test() -> None:
    received: list[dict] = []
    attempts = {"n": 0}

    class Graph(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length)
            attempts["n"] += 1
            received.append({
                "path": self.path,
                "auth": self.headers.get("Authorization"),
                "body": json.loads(body.decode("utf-8")),
            })
            # Primo tentativo 500: il modulo deve ritentare e riuscire.
            if attempts["n"] == 1:
                self.send_response(500)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            payload = json.dumps({"messages": [{"id": f"wamid.test{attempts['n']}"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Graph)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "secrets.env").write_text(
                "WHATSAPP_CLOUD_TOKEN=t0ken\n"
                "WHATSAPP_PHONE_NUMBER_ID=1234567890\n"
                "WHATSAPP_APP_SECRET=appsecret\n"
                "WHATSAPP_VERIFY_TOKEN=verify-me\n",
                encoding="utf-8",
            )
            os.chmod(base / "secrets.env", 0o600)
            creds = credentials(base)
            assert creds["phone_id"] == "1234567890"
            assert creds["token"] == "t0ken"

            assert handshake(
                {"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "42"},
                "verify-me",
            ) == "42"
            assert handshake(
                {"hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "42"},
                "verify-me",
            ) is None

            body = b'{"entry":[]}'
            good = "sha256=" + hmac.new(b"appsecret", body, hashlib.sha256).hexdigest()
            assert verify_signature(body, good, "appsecret") is True
            assert verify_signature(body + b" ", good, "appsecret") is False
            assert verify_signature(body, good, "altro") is False

            parsed = parse_webhook({"entry": [{"changes": [{"value": {
                "messages": [{"id": "wamid.a", "from": "393331112222", "type": "text",
                              "timestamp": "1700", "text": {"body": "Ciao"}}],
                "statuses": [{"id": "wamid.a", "status": "delivered", "recipient_id": "393331112222"}],
            }}]}]})
            assert parsed["messages"][0]["from"] == "+393331112222", parsed
            assert parsed["messages"][0]["text"] == "Ciao"
            assert parsed["statuses"][0]["status"] == "delivered"

            seen = Dedupe(base)
            assert seen.first_time("wamid.a") is True
            assert seen.first_time("wamid.a") is False
            assert Dedupe(base).first_time("wamid.a") is False

            result = send_text(
                "+393331112222",
                "ciao " * 1200,  # oltre 4.096 caratteri: due invii
                token="t0ken",
                phone_id="1234567890",
                base_url=f"http://127.0.0.1:{server.server_port}",
                retries=1,
                retry_delay=0,
            )
            assert result["ok"] is True, result
            assert result["sent"] == 2, result
            assert received[0]["auth"] == "Bearer t0ken"
            assert received[0]["path"].endswith("/1234567890/messages")
            assert received[0]["body"]["type"] == "text"
    finally:
        server.shutdown()
        server.server_close()

    # Errore Meta fuori finestra: motivo leggibile, nessuna eccezione.
    outside = send_text(
        "+393331112222",
        "ciao",
        token="t",
        phone_id="1",
        retries=0,
        transport=lambda *_: (400, json.dumps(
            {"error": {"code": 131047, "message": "Re-engagement required"}}
        )),
    )
    assert outside["ok"] is False
    assert outside["reason"] == "outside_window", outside
    assert outside["code"] == 131047
    print("SELF-TEST OK")


def main() -> int:
    parser = argparse.ArgumentParser(description="Trasporto WhatsApp Cloud API")
    parser.add_argument("--check", action="store_true", help="verifica le credenziali (solo nomi)")
    parser.add_argument("--send", default="", help="numero destinatario, es. +39333…")
    parser.add_argument("--text", default="")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.check:
        try:
            found = credentials()
        except ValueError as exc:
            print(f"wa_cloud: {exc}", file=sys.stderr)
            return 1
        names = [SECRET_KEYS[field][0] for field in REQUIRED if found.get(field)]
        print(json.dumps({"ok": True, "configured": names}, ensure_ascii=False))
        return 0
    if args.send:
        try:
            result = send_text(args.send, args.text)
        except ValueError as exc:
            print(f"wa_cloud: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["ok"] else 1
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
