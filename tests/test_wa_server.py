"""Test del server webhook Cloud API e del ponte verso OpenClaw (senza rete)."""
import hashlib
import hmac
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import wa_cloud  # noqa: E402
import wa_server  # noqa: E402


def wait_for(predicate, timeout: float = 5.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


class FakeServer:
    """Server HTTP usa-e-getta che registra le richieste ricevute."""

    def __init__(self, handler_body):
        received = self.received = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length)
                received.append({
                    "path": self.path,
                    "headers": dict(self.headers),
                    "body": json.loads(raw.decode("utf-8")) if raw else {},
                })
                status, payload = handler_body(raw)
                body = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_port}"

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def graph_ok(raw):
    return 200, {"messages": [{"id": "wamid.out"}]}


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        (self.base / "secrets.env").write_text(
            "WHATSAPP_CLOUD_TOKEN=t0ken\n"
            "WHATSAPP_PHONE_NUMBER_ID=123\n"
            "WHATSAPP_APP_SECRET=appsecret\n"
            "WHATSAPP_VERIFY_TOKEN=verify-me\n",
            encoding="utf-8",
        )
        os.chmod(self.base / "secrets.env", 0o600)
        self.graph = FakeServer(graph_ok)
        self.gateway = FakeServer(lambda raw: (200, {"choices": [{
            "message": {"role": "assistant", "content": "Ciao!"},
        }]}))
        self.settings = wa_server.Settings(
            base=self.base,
            port=0,
            workers=1,
            gateway_url=self.gateway.url + "/v1/chat/completions",
            gateway_token="gw",
            graph_base_url=self.graph.url,
            learn=False,
        )
        self.creds = wa_cloud.credentials(self.base)
        self.sent = []

    def tearDown(self):
        for item in ("server", "processor"):
            value = getattr(self, item, None)
            if value is not None:
                if item == "server":
                    value.shutdown()
                    value.server_close()
                else:
                    value.stop()
        self.graph.close()
        self.gateway.close()
        self._tmp.cleanup()

    def start(self, sender=None):
        self.processor = wa_server.Processor(
            self.settings,
            agent=wa_server.GatewayAgent(self.settings.gateway_url, "gw", retries=0),
            sender=sender or (lambda phone, text: self.sent.append((phone, text)) or {
                "ok": True, "sent": 1, "reason": "",
            }),
        )
        self.processor.start()
        self.server = wa_server.make_server(self.settings, self.creds, self.processor)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.port = self.server.server_port
        return self

    def request(self, method, path, body=b"", headers=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=body or None,
            headers=headers or {}, method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return int(response.status), response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            return int(exc.code), exc.read().decode("utf-8", "replace")

    def post(self, payload, secret="appsecret", signature=None, path=wa_server.WEBHOOK_PATH):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        header = signature
        if header is None and secret:
            header = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        headers = {"Content-Type": "application/json"}
        if header:
            headers["X-Hub-Signature-256"] = header
        return self.request("POST", path, body, headers)


def payload(message_id="wamid.1", sender="393331112222", text="A che ora aprite?",
            kind="text", **extra):
    message = {
        "id": message_id, "from": sender, "type": kind,
        "timestamp": "1700", **extra,
    }
    if text is not None:
        message["text"] = {"body": text}
    return {"entry": [{"changes": [{"value": {"messages": [message]}}]}]}


class WebhookTests(Base):
    def test_handshake_and_health(self):
        self.start()
        status, body = self.request(
            "GET", "/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=verify-me&hub.challenge=42")
        self.assertEqual((status, body), (200, "42"))
        self.assertEqual(self.request(
            "GET", "/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=no&hub.challenge=42")[0], 403)
        status, body = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["ok"])
        self.assertEqual(self.request("GET", "/dashboard")[0], 404)

    def test_rejects_missing_or_wrong_signature(self):
        self.start()
        self.assertEqual(self.post(payload(), secret=None)[0], 403)
        self.assertEqual(self.post(payload(), signature="sha256=" + "0" * 64)[0], 403)
        self.assertEqual(self.sent, [])

    def test_valid_message_is_answered_once(self):
        self.start()
        self.assertEqual(self.post(payload())[0], 200)
        self.assertTrue(wait_for(lambda: self.sent))
        self.assertEqual(self.sent, [("+393331112222", "Ciao!")])
        # Il retry di Meta sullo stesso wamid non produce una seconda risposta.
        self.assertEqual(self.post(payload())[0], 200)
        time.sleep(0.2)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.graph.received, [])

    def test_gateway_request_carries_auth_and_session(self):
        self.start()
        self.post(payload())
        self.assertTrue(wait_for(lambda: self.gateway.received))
        request = self.gateway.received[0]
        self.assertEqual(request["headers"].get("Authorization"), "Bearer gw")
        self.assertEqual(request["body"]["model"], "openclaw/default")
        self.assertEqual(request["body"]["user"], "wa:393331112222")
        self.assertEqual(request["body"]["messages"][0]["content"], "A che ora aprite?")

    def test_media_without_caption_gets_context(self):
        self.start()
        self.post(payload(kind="image", text=None,
                          image={"id": "media-1", "mime_type": "image/jpeg"}))
        self.assertTrue(wait_for(lambda: self.gateway.received))
        content = self.gateway.received[0]["body"]["messages"][0]["content"]
        self.assertIn("immagine", content)

    def test_status_only_payload_is_ignored(self):
        self.start()
        status_payload = {"entry": [{"changes": [{"value": {"statuses": [{
            "id": "wamid.out", "status": "delivered", "recipient_id": "393331112222",
        }]}}]}]}
        self.assertEqual(self.post(status_payload)[0], 200)
        time.sleep(0.2)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.gateway.received, [])

    def test_malformed_json_is_acknowledged(self):
        self.start()
        self.assertEqual(self.post(b"{non json")[0], 200)

    def test_queue_full_returns_503_without_marking_seen(self):
        self.processor = wa_server.Processor(self.settings, agent=object(),
                                             sender=lambda *_: {"ok": True})
        self.processor.queue = wa_server.queue.Queue(maxsize=1)
        self.processor.queue.put_nowait({"id": "occupato"})
        self.server = wa_server.make_server(self.settings, self.creds, self.processor)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.port = self.server.server_port
        self.assertEqual(self.post(payload(message_id="wamid.full"))[0], 503)
        self.assertFalse(self.processor.dedupe.seen("wamid.full"))

    def test_agent_failure_sends_fallback_once(self):
        self.gateway.close()
        self.gateway = FakeServer(lambda raw: (500, {"error": {"message": "down"}}))
        self.settings.gateway_url = self.gateway.url + "/v1/chat/completions"
        self.start()
        self.post(payload(message_id="wamid.fallback"))
        self.assertTrue(wait_for(lambda: self.sent))
        self.assertEqual(self.sent[0][0], "+393331112222")
        self.assertEqual(self.sent[0][1], wa_server.FALLBACK_TEXT)

    def test_bsuid_sender_is_not_treated_as_a_phone(self):
        self.start()
        self.post(payload(sender="US.1349abc", message_id="wamid.bsuid"))
        time.sleep(0.3)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.gateway.received, [])


class GatewayAgentTests(Base):
    def test_parses_content_parts(self):
        self.gateway.close()
        self.gateway = FakeServer(lambda raw: (200, {"choices": [{
            "message": {"content": [{"type": "text", "text": "Ciao "},
                                    {"type": "text", "text": "Mario"}]}}]}))
        agent = wa_server.GatewayAgent(self.gateway.url, "gw", retries=0)
        self.assertEqual(agent.reply("+393331112222", "ciao"), ("Ciao Mario", ""))

    def test_error_reasons(self):
        for status, reason in ((401, "gateway_auth"), (409, "gateway_archived"),
                               (503, "gateway_http_503")):
            self.gateway.close()
            self.gateway = FakeServer(lambda raw, code=status: (code, {"error": {}}))
            agent = wa_server.GatewayAgent(self.gateway.url, "gw", retries=0)
            self.assertEqual(agent.reply("+393331112222", "ciao"), ("", reason))

    def test_unreachable_and_empty(self):
        agent = wa_server.GatewayAgent("http://127.0.0.1:1/v1/chat/completions", "", retries=0)
        self.assertEqual(agent.reply("+393331112222", "ciao"), ("", "gateway_unreachable"))
        empty = wa_server.GatewayAgent(self.gateway.url, "", retries=0)
        self.assertEqual(empty.reply("+393331112222", "ciao"), ("Ciao!", ""))


class EnableChatApiTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.path = self.root / "openclaw.json"

    def tearDown(self):
        self._tmp.cleanup()

    def test_enables_and_preserves_existing_config(self):
        self.path.write_text(json.dumps({
            "gateway": {"mode": "local", "auth": {"token": "x"}},
            "agents": {"defaults": {"model": {"primary": "google/gemini"}}},
        }), encoding="utf-8")
        result = wa_server.enable_chat_api(self.path)
        self.assertTrue(result["changed"])
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertTrue(saved["gateway"]["http"]["endpoints"]["chatCompletions"]["enabled"])
        self.assertEqual(saved["gateway"]["auth"]["token"], "x")
        self.assertEqual(saved["agents"]["defaults"]["model"]["primary"], "google/gemini")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertFalse(wa_server.enable_chat_api(self.path)["changed"])

    def test_explicit_disable_is_respected_until_forced(self):
        self.path.write_text(json.dumps({"gateway": {"http": {"endpoints": {
            "chatCompletions": {"enabled": False}}}}}), encoding="utf-8")
        blocked = wa_server.enable_chat_api(self.path)
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["reason"], "chat_completions_disabled")
        self.assertTrue(wa_server.enable_chat_api(self.path, force=True)["changed"])

    def test_missing_or_invalid_config(self):
        with self.assertRaises(ValueError):
            wa_server.enable_chat_api(self.path)
        self.path.write_text("{rotto", encoding="utf-8")
        with self.assertRaises(ValueError):
            wa_server.enable_chat_api(self.path)

    def test_gateway_token_from_config(self):
        self.path.write_text(json.dumps({"gateway": {"auth": {"token": "tok"}}}),
                             encoding="utf-8")
        old = os.environ.pop("OPENCLAW_GATEWAY_TOKEN", None)
        try:
            self.assertEqual(wa_server._gateway_token(self.path), "tok")
        finally:
            if old is not None:
                os.environ["OPENCLAW_GATEWAY_TOKEN"] = old


class HelperTests(Base):
    def test_mask_sender_keeps_it_recognisable(self):
        masked = wa_server.mask_sender("+393331112222")
        self.assertTrue(masked.startswith("+393"))
        self.assertTrue(masked.endswith("222"))
        self.assertNotIn("3331112222", masked)
        self.assertEqual(wa_server.mask_sender(""), "***")

    def test_message_text_uses_caption_or_context(self):
        self.assertEqual(wa_server.message_text({"type": "text", "text": " ciao "}), "ciao")
        self.assertIn("immagine", wa_server.message_text({"type": "image", "text": ""}))
        self.assertEqual(wa_server.message_text({"type": "sconosciuto"}), "")

    def test_log_never_contains_the_phone_or_the_text(self):
        wa_server.log_event("sent", self.base,
                            sender=wa_server.mask_sender("+393331112222"), sent=1)
        path = wa_server.log_path(self.base)
        text = path.read_text(encoding="utf-8")
        self.assertIn('"event": "sent"', text)
        self.assertNotIn("3331112222", text)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_status_reports_names_not_values(self):
        report = wa_server.status(base=self.base, config_path=self.base / "openclaw.json", port=1)
        self.assertTrue(report["ok"])
        self.assertIn("WHATSAPP_CLOUD_TOKEN", report["credentials"]["configured"])
        self.assertNotIn("t0ken", json.dumps(report))
        self.assertFalse(report["gateway"]["chat_api"])
        self.assertFalse(report["service"]["up"])

    def test_status_lists_missing_names_only(self):
        empty = self.base / "vuoto"
        empty.mkdir()
        report = wa_server.status(base=empty, config_path=empty / "openclaw.json", port=1)
        self.assertFalse(report["ok"])
        self.assertEqual(set(report["credentials"]["missing"]),
                         set(config.whatsapp_secret_names(required_only=True)))

    def test_processor_rejects_empty_and_reports_send_failure(self):
        class Agent:
            def reply(self, phone, text):
                return "ciao", ""

        processor = wa_server.Processor(
            self.settings, agent=Agent(),
            sender=lambda *_: {"ok": False, "sent": 0, "reason": "outside_window"},
        )
        empty = processor.handle({"from": "+393331112222", "is_phone": True,
                                  "type": "sconosciuto", "text": ""})
        self.assertEqual(empty, {"ok": False, "reason": "empty_message"})
        failed = processor.handle({"from": "+393331112222", "is_phone": True,
                                   "type": "text", "text": "ciao"})
        self.assertEqual(failed, {"ok": False, "reason": "outside_window"})
        self.assertEqual(processor.failed, 0)
        self.assertEqual(processor._locks, {})

    def test_unsupported_sender_never_reaches_the_agent(self):
        processor = wa_server.Processor(self.settings, agent=object(),
                                        sender=lambda *_: {"ok": True})
        result = processor.handle({"from": "US.1349abc", "is_phone": False,
                                   "type": "text", "text": "ciao"})
        self.assertEqual(result, {"ok": False, "reason": "unsupported_sender"})


class CredentialNameTests(unittest.TestCase):
    def test_transport_and_config_share_the_same_names(self):
        self.assertIs(wa_cloud.SECRET_KEYS, config.WHATSAPP_SECRETS)
        self.assertEqual(wa_cloud.REQUIRED, config.WHATSAPP_REQUIRED)

    def test_example_file_lists_every_canonical_name(self):
        text = (ROOT / "secrets.env.example").read_text(encoding="utf-8")
        for name in config.whatsapp_secret_names():
            self.assertRegex(text, rf"(?m)^{name}=", name)
        for name in config.TELEGRAM_SECRETS:
            self.assertRegex(text, rf"(?m)^{name}=", name)

    def test_setup_and_doctor_use_the_shared_names(self):
        setup = (ROOT / "setup.py").read_text(encoding="utf-8")
        doctor = (ROOT / "doctor.py").read_text(encoding="utf-8")
        for source in (setup, doctor):
            self.assertIn("config.whatsapp_secret_names", source)
            self.assertNotRegex(source, r"WHATSAPP_CLOUD_TOKEN\s*=")


if __name__ == "__main__":
    unittest.main()
