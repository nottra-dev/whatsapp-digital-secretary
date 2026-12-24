#!/usr/bin/env python3
"""Server webhook della WhatsApp Cloud API, collegato all'agente OpenClaw.

Fa tre cose, e nient'altro:

1. **Riceve** i webhook Meta su `POST /webhooks/whatsapp`: controlla
   `X-Hub-Signature-256` sul corpo esatto, scarta i retry dello stesso `wamid`
   e risponde `200` subito (Meta richiede una risposta rapida, non la risposta
   al cliente).
2. **Passa il testo all'agente** OpenClaw tramite l'API HTTP locale
   OpenAI-compatibile (`POST /v1/chat/completions`, modello `openclaw/default`),
   su `127.0.0.1` e con il token del gateway. Ogni cliente usa una sessione
   stabile (`user=wa:<numero>`), quindi l'agente ricorda la conversazione.
3. **Invia la risposta** con `wa_cloud.send_text`, che spezza i messaggi lunghi
   e traduce gli errori Meta in motivi leggibili.

La coda è interna e limitata: se è piena il webhook risponde `503` e Meta
ritenta, invece di perdere il messaggio. Un messaggio viene marcato come visto
solo dopo essere entrato in coda.

Solo `/webhooks/whatsapp` e `/healthz` esistono; la dashboard non è esposta.
I log non contengono né il testo dei messaggi né i numeri completi.

Uso:
    python3 wa_server.py --check
    python3 wa_server.py --enable-chat-api
    python3 wa_server.py --serve --host 127.0.0.1 --port 8790
    python3 wa_server.py --self-test
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import queue
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import config
import wa_cloud

WEBHOOK_PATH = "/webhooks/whatsapp"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8790
GATEWAY_URL = "http://127.0.0.1:18789/v1/chat/completions"
GATEWAY_MODEL = "openclaw/default"
GATEWAY_TIMEOUT = 120.0
MAX_BODY = 1024 * 1024
QUEUE_SIZE = 200
MAX_REPLY = 20_000
FALLBACK_TEXT = "In questo momento non riesco a rispondere. Riprova tra qualche minuto."
LOG_LIMIT = 500_000

# Messaggi senza testo: l'agente deve sapere cosa è arrivato, senza inventare.
MEDIA_PLACEHOLDER = {
    "image": "Il cliente ha inviato un'immagine (allegato non scaricato).",
    "video": "Il cliente ha inviato un video (allegato non scaricato).",
    "audio": "Il cliente ha inviato un messaggio vocale (allegato non scaricato).",
    "document": "Il cliente ha inviato un documento (allegato non scaricato).",
    "sticker": "Il cliente ha inviato uno sticker.",
}


def _base(base: Path | None = None) -> Path:
    folder = Path(base or config.BASE)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def log_path(base: Path | None = None) -> Path:
    return _base(base) / "wa_server.log"


def mask_sender(value: str) -> str:
    """Numero leggibile in un log senza conservarlo per intero."""
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if len(digits) >= 7:
        return "+" + digits[:3] + "*" * (len(digits) - 6) + digits[-3:]
    return "***"


def log_event(event: str, base: Path | None = None, **fields) -> None:
    """Una riga JSON per evento: mai testo dei messaggi, mai segreti."""
    try:
        path = log_path(base)
        entry: dict[str, object] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "event": event,
        }
        for key, value in fields.items():
            if isinstance(value, (str, int, float, bool)) or value is None:
                entry[key] = value
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        os.chmod(path, 0o600)
        if path.stat().st_size > LOG_LIMIT:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-1000:]
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        pass


def message_text(message: dict) -> str:
    """Testo da passare all'agente; per i media senza didascalia, un contesto."""
    text = str(message.get("text") or "").strip()
    if text:
        return text
    kind = str(message.get("type") or "")
    return MEDIA_PLACEHOLDER.get(kind, "")


def _gateway_token(config_path: Path | None = None) -> str:
    """Token del gateway da ambiente o da openclaw.json, senza mai stamparlo."""
    for name in ("OPENCLAW_GATEWAY_TOKEN", "OPENCLAW_GATEWAY_PASSWORD"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    path = Path(config_path or config.OPENCLAW_CONFIG)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return ""
    gateway = data.get("gateway") if isinstance(data, dict) else None
    auth = gateway.get("auth") if isinstance(gateway, dict) else None
    if not isinstance(auth, dict):
        return ""
    for key in ("token", "password"):
        value = str(auth.get(key) or "").strip()
        if value:
            return value
    return ""


@dataclass
class Settings:
    base: Path | None = None
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    workers: int = 2
    gateway_url: str = GATEWAY_URL
    gateway_token: str = ""
    graph_base_url: str = wa_cloud.GRAPH_BASE
    learn: bool = True
    queue_size: int = QUEUE_SIZE


class GatewayAgent:
    """Un turno dell'agente OpenClaw via API HTTP locale."""

    def __init__(self, url: str = GATEWAY_URL, token: str = "",
                 timeout: float = GATEWAY_TIMEOUT, retries: int = 1,
                 retry_delay: float = 0.5):
        self.url = url
        self.token = token
        self.timeout = timeout
        self.retries = max(0, int(retries))
        self.retry_delay = max(0.0, float(retry_delay))

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "x-openclaw-message-channel": "whatsapp",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def reply(self, phone: str, text: str) -> tuple[str, str]:
        """Ritorna `(risposta, motivo)`: motivo vuoto solo se c'è una risposta."""
        digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
        payload = {
            "model": GATEWAY_MODEL,
            "user": f"wa:{digits or phone}",
            "messages": [{"role": "user", "content": str(text or "")[:wa_cloud.MAX_TEXT]}],
            "stream": False,
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        status, raw = 0, ""
        for attempt in range(self.retries + 1):
            request = urllib.request.Request(
                self.url, data=body, headers=self._headers(), method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    status, raw = int(response.status), response.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as exc:
                status = int(exc.code)
                try:
                    raw = exc.read().decode("utf-8", "replace")
                except Exception:
                    raw = ""
            except Exception:
                status, raw = 0, ""
            if 200 <= status < 300:
                break
            if status != 0 and not 500 <= status < 600:
                break
            if attempt < self.retries:
                time.sleep(self.retry_delay * (attempt + 1))
        if status == 409:
            return "", "gateway_archived"
        if status in {401, 403}:
            return "", "gateway_auth"
        if not 200 <= status < 300:
            return "", "gateway_unreachable" if status == 0 else f"gateway_http_{status}"
        try:
            data = json.loads(raw)
            choices = data.get("choices") or []
            message = (choices[0] or {}).get("message") or {}
            content = message.get("content")
            if isinstance(content, list):
                content = "".join(
                    str(part.get("text") or "") for part in content if isinstance(part, dict)
                )
            answer = str(content or "").strip()
        except Exception:
            return "", "gateway_bad_response"
        if not answer:
            return "", "gateway_empty"
        return answer[:MAX_REPLY], ""


class Processor:
    """Coda con un lavoratore per cliente: l'ordine dei messaggi resta giusto."""

    def __init__(self, settings: Settings, agent=None, sender=None,
                 dedupe: wa_cloud.Dedupe | None = None):
        self.settings = settings
        self.agent = agent or GatewayAgent(
            settings.gateway_url, settings.gateway_token,
        )
        self.sender = sender or self._send
        self.dedupe = dedupe or wa_cloud.Dedupe(settings.base)
        self.queue: queue.Queue = queue.Queue(maxsize=max(1, int(settings.queue_size)))
        # Un lock per cliente con conteggio dei riferimenti: il dizionario resta
        # limitato ai clienti in lavorazione e non cresce con lo storico.
        self._locks: dict[str, list] = {}
        self._locks_guard = threading.Lock()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self.processed = 0
        self.failed = 0

    def _send(self, phone: str, text: str) -> dict:
        return wa_cloud.send_text(
            phone, text, base=self.settings.base, base_url=self.settings.graph_base_url,
        )

    def start(self) -> None:
        for index in range(max(1, int(self.settings.workers))):
            thread = threading.Thread(
                target=self._loop, name=f"wa-worker-{index + 1}", daemon=True,
            )
            thread.start()
            self._threads.append(thread)

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        for thread in self._threads:
            thread.join(timeout=timeout)

    def submit(self, message: dict) -> bool:
        """Accoda senza bloccare il webhook; False se la coda è piena."""
        try:
            self.queue.put_nowait(message)
            return True
        except queue.Full:
            return False

    def pending(self) -> int:
        return int(self.queue.qsize())

    @contextlib.contextmanager
    def _sender_guard(self, key: str):
        """Serializza i messaggi dello stesso cliente, senza far crescere la mappa."""
        with self._locks_guard:
            entry = self._locks.get(key)
            if entry is None:
                entry = self._locks[key] = [threading.Lock(), 0]
            entry[1] += 1
        lock = entry[0]
        lock.acquire()
        try:
            yield
        finally:
            lock.release()
            with self._locks_guard:
                entry[1] -= 1
                if entry[1] <= 0 and self._locks.get(key) is entry:
                    self._locks.pop(key, None)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                message = self.queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self.handle(message)
            except Exception:
                # Un messaggio rotto non deve fermare il lavoratore.
                self.failed += 1
                log_event("handler_error", self.settings.base,
                          sender=mask_sender(message.get("from", "")))
            finally:
                self.queue.task_done()

    def _learn(self, message: dict, reply: str = "") -> None:
        if not self.settings.learn or not message.get("is_phone"):
            return
        try:
            import live

            if reply:
                live.record_outbound(message["from"], reply, message.get("text") or "",
                                     base=self.settings.base)
            else:
                live.record_inbound(message["from"], message.get("text") or "",
                                    base=self.settings.base)
        except Exception:
            # La memoria non è indispensabile per rispondere.
            pass

    def handle(self, message: dict) -> dict:
        phone = str(message.get("from") or "")
        if not message.get("is_phone", True):
            log_event("unsupported_sender", self.settings.base, sender=mask_sender(phone))
            return {"ok": False, "reason": "unsupported_sender"}
        text = message_text(message)
        if not text:
            log_event("empty_message", self.settings.base,
                      sender=mask_sender(phone), type=message.get("type"))
            return {"ok": False, "reason": "empty_message"}
        with self._sender_guard(phone):
            self._learn(message)
            answer, reason = self.agent.reply(phone, text)
            from_agent = bool(answer)
            if not from_agent:
                self.failed += 1
                log_event("agent_error", self.settings.base,
                          sender=mask_sender(phone), reason=reason)
                answer = FALLBACK_TEXT
            # La riga di cortesia non deve entrare in memoria né in cache: non è
            # una risposta dell'agente e non va riusata con un altro cliente.
            if from_agent:
                self._learn(message, answer)
            try:
                result = self.sender(phone, answer)
            except ValueError as exc:
                log_event("send_invalid", self.settings.base, reason=str(exc)[:120])
                return {"ok": False, "reason": "send_invalid"}
            ok = bool(result.get("ok"))
            log_event("sent" if ok else "send_failed", self.settings.base,
                      sender=mask_sender(phone), sent=int(result.get("sent") or 0),
                      reason=str(result.get("reason") or ""))
            self.processed += 1
            return {"ok": ok, "reason": str(result.get("reason") or "")}


class Handler(BaseHTTPRequestHandler):
    server_version = "GinaWhatsApp/1.0"
    protocol_version = "HTTP/1.1"
    settings: Settings
    creds: dict
    processor: Processor

    def log_message(self, *_args) -> None:  # noqa: D401 - silenzia stderr
        return

    def _send_bytes(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def _json(self, status: int, value: dict) -> None:
        self._send_bytes(status, json.dumps(value, ensure_ascii=False).encode("utf-8"),
                         "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802 - API di BaseHTTPRequestHandler
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in {"/healthz", "/health"}:
            self._json(200, {
                "ok": True,
                "queued": self.processor.pending(),
                "processed": self.processor.processed,
                "failed": self.processor.failed,
            })
            return
        if parsed.path == WEBHOOK_PATH:
            query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            challenge = wa_cloud.handshake(query, self.creds["verify_token"])
            if challenge is None:
                log_event("handshake_rejected", self.settings.base)
                self._json(403, {"ok": False})
                return
            log_event("handshake_ok", self.settings.base)
            self._send_bytes(200, str(challenge).encode("utf-8"), "text/plain; charset=utf-8")
            return
        self._json(404, {"ok": False})

    def do_POST(self) -> None:  # noqa: N802 - API di BaseHTTPRequestHandler
        if urllib.parse.urlparse(self.path).path != WEBHOOK_PATH:
            self._json(404, {"ok": False})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            self.close_connection = True
            self._json(411, {"ok": False})
            return
        if length <= 0:
            self.close_connection = True
            self._json(400, {"ok": False})
            return
        if length > MAX_BODY:
            # Il corpo non viene letto: chiudere la connessione evita che i
            # byte rimasti vengano interpretati come una seconda richiesta.
            self.close_connection = True
            log_event("body_too_large", self.settings.base, length=length)
            self._json(413, {"ok": False})
            return
        body = self.rfile.read(length)
        if not wa_cloud.verify_signature(
            body, self.headers.get("X-Hub-Signature-256"), self.creds["app_secret"],
        ):
            log_event("signature_rejected", self.settings.base)
            self._json(403, {"ok": False})
            return
        try:
            payload = json.loads(body.decode("utf-8"))
        except Exception:
            # Un corpo malformato non migliora con i retry di Meta: 200 e log.
            log_event("invalid_json", self.settings.base)
            self._json(200, {"ok": True, "queued": 0, "duplicates": 0})
            return
        parsed = wa_cloud.parse_webhook(payload)
        queued = duplicates = 0
        full = False
        for message in parsed["messages"]:
            message_id = str(message.get("id") or "")
            if self.processor.dedupe.seen(message_id):
                duplicates += 1
                continue
            if not self.processor.submit(message):
                full = True
                break
            self.processor.dedupe.remember(message_id)
            queued += 1
        if full:
            # Meta ritenta: nessun messaggio è stato perso né segnato come visto.
            log_event("queue_full", self.settings.base, queued=queued)
            self._json(503, {"ok": False, "queued": queued})
            return
        log_event("webhook", self.settings.base, queued=queued, duplicates=duplicates,
                  statuses=len(parsed["statuses"]))
        self._json(200, {"ok": True, "queued": queued, "duplicates": duplicates})


def make_server(settings: Settings, creds: dict, processor: Processor,
                port: int | None = None) -> ThreadingHTTPServer:
    handler = type("WaHandler", (Handler,), {
        "settings": settings, "creds": creds, "processor": processor,
    })
    server = ThreadingHTTPServer((settings.host, int(port or settings.port)), handler)
    server.daemon_threads = True
    return server


def start(settings: Settings | None = None) -> tuple[ThreadingHTTPServer, Processor]:
    """Credenziali, processore e server pronti; solleva ValueError se mancano."""
    settings = settings or Settings()
    if not settings.gateway_token:
        settings.gateway_token = _gateway_token()
    creds = wa_cloud.credentials(settings.base)
    processor = Processor(settings)
    processor.start()
    server = make_server(settings, creds, processor)
    return server, processor


def enable_chat_api(config_path: Path | None = None, force: bool = False,
                    base: Path | None = None) -> dict:
    """Accende l'endpoint OpenAI-compatibile del gateway, senza toccare altro.

    Se la chiave esiste già con `enabled: false` la scelta dell'utente resta:
    per cambiarla serve `--force`.
    """
    path = Path(config_path or config.OPENCLAW_CONFIG).expanduser()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"configurazione OpenClaw non trovata: {path}") from None
    except Exception as exc:
        raise ValueError(f"configurazione OpenClaw non leggibile: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("configurazione OpenClaw non valida")
    gateway = data.setdefault("gateway", {})
    if not isinstance(gateway, dict):
        raise ValueError("gateway non è un oggetto")
    http_cfg = gateway.setdefault("http", {})
    if not isinstance(http_cfg, dict):
        raise ValueError("gateway.http non è un oggetto")
    endpoints = http_cfg.setdefault("endpoints", {})
    if not isinstance(endpoints, dict):
        raise ValueError("gateway.http.endpoints non è un oggetto")
    chat = endpoints.setdefault("chatCompletions", {})
    if not isinstance(chat, dict):
        raise ValueError("gateway.http.endpoints.chatCompletions non è un oggetto")
    if chat.get("enabled") is True:
        return {"ok": True, "changed": False, "path": str(path)}
    if chat.get("enabled") is False and not force:
        return {
            "ok": False,
            "changed": False,
            "reason": "chat_completions_disabled",
            "path": str(path),
            "action": "openclaw config set 'gateway.http.endpoints.chatCompletions.enabled' true",
        }
    chat["enabled"] = True
    folder = path.parent
    folder.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(path, path.with_name(path.name + ".bak-wa-server"))
    except OSError:
        pass
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    log_event("chat_api_enabled", base)
    return {"ok": True, "changed": True, "path": str(path)}


def _probe_service(port: int, host: str = "127.0.0.1", timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://{host}:{int(port)}/healthz", timeout=timeout) as r:
            return int(r.status) == 200
    except Exception:
        return False


def status(base: Path | None = None, config_path: Path | None = None,
           port: int = DEFAULT_PORT) -> dict:
    """Stato leggibile: nomi configurati, mai valori."""
    try:
        found = wa_cloud.credentials(base)
        configured = [config.WHATSAPP_SECRETS[field][0]
                      for field in config.WHATSAPP_REQUIRED if found.get(field)]
        missing: list[str] = []
    except ValueError as exc:
        configured = []
        missing = [name.strip() for name in str(exc).split(":", 1)[-1].split(",") if name.strip()]
    path = Path(config_path or config.OPENCLAW_CONFIG)
    chat_api = False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        chat_api = bool(
            ((data.get("gateway") or {}).get("http") or {})
            .get("endpoints", {}).get("chatCompletions", {}).get("enabled")
        )
    except Exception:
        chat_api = False
    return {
        "ok": not missing,
        "credentials": {"configured": configured, "missing": missing},
        "gateway": {"chat_api": chat_api, "token": bool(_gateway_token(path))},
        "service": {"port": int(port), "up": _probe_service(port)},
    }


def self_test() -> None:
    import hashlib
    import hmac
    import tempfile

    sent: list[tuple[str, str]] = []
    token_seen: list[str] = []

    class Gateway(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            token_seen.append(self.headers.get("Authorization") or "")
            assert body["model"] == GATEWAY_MODEL, body
            assert body["user"].startswith("wa:"), body
            payload = json.dumps({"choices": [{"message": {
                "role": "assistant", "content": "Ciao, come posso aiutarti?",
            }}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    gateway = ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=gateway.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "secrets.env").write_text(
                "WHATSAPP_CLOUD_TOKEN=t0ken\n"
                "WHATSAPP_PHONE_NUMBER_ID=123\n"
                "WHATSAPP_APP_SECRET=appsecret\n"
                "WHATSAPP_VERIFY_TOKEN=verify-me\n",
                encoding="utf-8",
            )
            os.chmod(root / "secrets.env", 0o600)
            settings = Settings(
                base=root,
                port=0,
                workers=1,
                gateway_url=f"http://127.0.0.1:{gateway.server_port}/v1/chat/completions",
                gateway_token="gw-token",
                learn=False,
            )
            creds = wa_cloud.credentials(root)

            def record(phone: str, text: str) -> dict:
                sent.append((phone, text))
                return {"ok": True, "sent": 1, "reason": ""}

            processor = Processor(settings, sender=record)
            processor.start()
            server = make_server(settings, creds, processor)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            host, port = "127.0.0.1", server.server_port

            def get(path: str) -> tuple[int, str]:
                with urllib.request.urlopen(f"http://{host}:{port}{path}", timeout=5) as r:
                    return int(r.status), r.read().decode("utf-8")

            assert get("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=verify-me"
                       "&hub.challenge=42") == (200, "42")
            try:
                get("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=no"
                    "&hub.challenge=42")
                raise AssertionError("handshake errato accettato")
            except urllib.error.HTTPError as exc:
                assert exc.code == 403, exc.code

            body = json.dumps({"entry": [{"changes": [{"value": {"messages": [{
                "id": "wamid.selftest", "from": "393331112222", "type": "text",
                "timestamp": "1700", "text": {"body": "A che ora aprite?"},
            }]}}]}]}).encode()
            signature = "sha256=" + hmac.new(b"appsecret", body, hashlib.sha256).hexdigest()

            def post(payload: bytes, header: str | None) -> int:
                request = urllib.request.Request(
                    f"http://{host}:{port}/webhooks/whatsapp", data=payload,
                    headers={"Content-Type": "application/json",
                             **({"X-Hub-Signature-256": header} if header else {})},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(request, timeout=5) as r:
                        return int(r.status)
                except urllib.error.HTTPError as exc:
                    return int(exc.code)

            assert post(body, None) == 403
            assert post(body, "sha256=" + "0" * 64) == 403
            assert post(body, signature) == 200
            assert post(body, signature) == 200  # retry Meta: dedupe

            deadline = time.time() + 5
            while not sent and time.time() < deadline:
                time.sleep(0.02)
            assert sent == [("+393331112222", "Ciao, come posso aiutarti?")], sent
            assert token_seen and token_seen[0] == "Bearer gw-token", token_seen

            # 503 su coda piena: il messaggio non viene marcato come visto.
            full_body = json.dumps({"entry": [{"changes": [{"value": {"messages": [{
                "id": "wamid.full", "from": "393331112222", "type": "text",
                "timestamp": "1701", "text": {"body": "C e posto?"},
            }]}}]}]}).encode()
            full_signature = "sha256=" + hmac.new(
                b"appsecret", full_body, hashlib.sha256).hexdigest()
            processor.queue = queue.Queue(maxsize=1)
            processor.queue.put_nowait({"id": "occupato"})
            assert post(full_body, full_signature) == 503
            assert not processor.dedupe.seen("wamid.full")

            server.shutdown()
            server.server_close()
            processor.stop()

            openclaw = root / "openclaw.json"
            openclaw.write_text(json.dumps({"gateway": {"mode": "local"}}), encoding="utf-8")
            first = enable_chat_api(openclaw, base=root)
            assert first["changed"] is True, first
            saved = json.loads(openclaw.read_text(encoding="utf-8"))
            assert saved["gateway"]["http"]["endpoints"]["chatCompletions"]["enabled"] is True
            assert saved["gateway"]["mode"] == "local"
            assert enable_chat_api(openclaw, base=root)["changed"] is False
            saved["gateway"]["http"]["endpoints"]["chatCompletions"]["enabled"] = False
            openclaw.write_text(json.dumps(saved), encoding="utf-8")
            assert enable_chat_api(openclaw, base=root)["ok"] is False
            assert enable_chat_api(openclaw, base=root, force=True)["changed"] is True
    finally:
        gateway.shutdown()
        gateway.server_close()
    print("SELF-TEST OK")


def main() -> int:
    parser = argparse.ArgumentParser(description="Webhook WhatsApp Cloud API per OpenClaw")
    parser.add_argument("--serve", action="store_true", help="avvia il server (foreground)")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--check", action="store_true", help="credenziali, gateway e servizio (solo nomi)")
    parser.add_argument("--enable-chat-api", action="store_true", help="accende /v1/chat/completions")
    parser.add_argument("--config", default="", help="percorso openclaw.json")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        self_test()
        return 0
    if args.enable_chat_api:
        try:
            result = enable_chat_api(args.config or None, force=args.force)
        except ValueError as exc:
            print(f"wa_server: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    if args.check:
        report = status(config_path=args.config or None, port=args.port)
        print(json.dumps(report, ensure_ascii=False))
        return 0 if report["ok"] else 1
    if args.serve:
        settings = Settings(host=args.host, port=args.port, workers=args.workers)
        try:
            server, processor = start(settings)
        except ValueError as exc:
            print(f"wa_server: {exc}", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"wa_server: porta {args.port} non disponibile: {exc}", file=sys.stderr)
            return 1
        log_event("started", settings.base, port=args.port, workers=args.workers)
        print(f"wa_server: in ascolto su http://{args.host}:{args.port}{WEBHOOK_PATH}",
              flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            server.server_close()
            processor.stop()
            log_event("stopped", settings.base)
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
