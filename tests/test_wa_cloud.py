"""Test del trasporto WhatsApp Cloud API (Meta), senza rete reale."""
import hashlib
import hmac
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import wa_cloud  # noqa: E402


class TempBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()


class CredentialsTests(TempBase):
    def _write(self, text: str) -> None:
        (self.base / "secrets.env").write_text(text, encoding="utf-8")
        os.chmod(self.base / "secrets.env", 0o600)

    def test_reads_file_and_ignores_comments(self):
        self._write(
            "# commento\n"
            "WHATSAPP_CLOUD_TOKEN=abc\n"
            'WHATSAPP_PHONE_NUMBER_ID="123"\n'
            "WHATSAPP_APP_SECRET=sec\n"
            "WHATSAPP_VERIFY_TOKEN=ver\n"
        )
        creds = wa_cloud.credentials(self.base)
        self.assertEqual(creds["token"], "abc")
        self.assertEqual(creds["phone_id"], "123")
        self.assertEqual(creds["verify_token"], "ver")

    def test_missing_names_only_never_values(self):
        self._write("WHATSAPP_CLOUD_TOKEN=super-segreto\n")
        with self.assertRaises(ValueError) as ctx:
            wa_cloud.credentials(self.base)
        message = str(ctx.exception)
        self.assertIn("WHATSAPP_PHONE_NUMBER_ID", message)
        self.assertNotIn("super-segreto", message)

    def test_environment_wins_over_file(self):
        self._write(
            "WHATSAPP_CLOUD_TOKEN=file\nWHATSAPP_PHONE_NUMBER_ID=1\n"
            "WHATSAPP_APP_SECRET=s\nWHATSAPP_VERIFY_TOKEN=v\n"
        )
        old = os.environ.get("WHATSAPP_CLOUD_TOKEN")
        os.environ["WHATSAPP_CLOUD_TOKEN"] = "env"
        try:
            self.assertEqual(wa_cloud.credentials(self.base)["token"], "env")
        finally:
            if old is None:
                os.environ.pop("WHATSAPP_CLOUD_TOKEN", None)
            else:
                os.environ["WHATSAPP_CLOUD_TOKEN"] = old


class HandshakeTests(unittest.TestCase):
    def test_valid_challenge(self):
        self.assertEqual(wa_cloud.handshake(
            {"hub.mode": "subscribe", "hub.verify_token": "v", "hub.challenge": "42"}, "v",
        ), "42")

    def test_wrong_token_mode_or_missing_challenge(self):
        self.assertIsNone(wa_cloud.handshake(
            {"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "42"}, "v"))
        self.assertIsNone(wa_cloud.handshake(
            {"hub.mode": "unsubscribe", "hub.verify_token": "v", "hub.challenge": "42"}, "v"))
        self.assertIsNone(wa_cloud.handshake({"hub.mode": "subscribe"}, "v"))
        self.assertIsNone(wa_cloud.handshake({"hub.challenge": "42"}, "v"))
        self.assertIsNone(wa_cloud.handshake(
            {"hub.mode": "subscribe", "hub.verify_token": "v", "hub.challenge": "42"}, ""))


class SignatureTests(unittest.TestCase):
    body = b'{"entry":[]}'

    def test_valid_signature(self):
        good = "sha256=" + hmac.new(b"appsecret", self.body, hashlib.sha256).hexdigest()
        self.assertTrue(wa_cloud.verify_signature(self.body, good, "appsecret"))
        self.assertTrue(wa_cloud.verify_signature(self.body, good.upper(), "appsecret"))

    def test_altered_body_or_secret(self):
        good = "sha256=" + hmac.new(b"appsecret", self.body, hashlib.sha256).hexdigest()
        self.assertFalse(wa_cloud.verify_signature(self.body + b" ", good, "appsecret"))
        self.assertFalse(wa_cloud.verify_signature(self.body, good, "altro"))
        self.assertFalse(wa_cloud.verify_signature(self.body, good[:-1] + "0", "appsecret"))

    def test_missing_or_malformed_header(self):
        self.assertFalse(wa_cloud.verify_signature(self.body, None, "appsecret"))
        self.assertFalse(wa_cloud.verify_signature(self.body, "abc", "appsecret"))
        self.assertFalse(wa_cloud.verify_signature(self.body, "sha256=", "appsecret"))
        self.assertFalse(wa_cloud.verify_signature(self.body, "sha256=abc", ""))

    def test_text_body_is_encoded_not_rejected(self):
        good = "sha256=" + hmac.new(b"appsecret", self.body, hashlib.sha256).hexdigest()
        self.assertTrue(wa_cloud.verify_signature(self.body.decode(), good, "appsecret"))


class ParseTests(unittest.TestCase):
    def test_text_message(self):
        parsed = wa_cloud.parse_webhook({"entry": [{"changes": [{"value": {"messages": [{
            "id": "wamid.1", "from": "393331112222", "type": "text", "timestamp": "1700",
            "text": {"body": "A che ora aprite?"},
        }]}}]}]})
        self.assertEqual(parsed["messages"], [{
            "id": "wamid.1", "from": "+393331112222", "is_phone": True,
            "type": "text", "timestamp": 1700,
            "text": "A che ora aprite?", "media_id": "", "filename": "", "mime": "",
        }])

    def test_bsuid_is_preserved_instead_of_becoming_a_fake_phone(self):
        parsed = wa_cloud.parse_webhook({"entry": [{"changes": [{"value": {"messages": [{
            "id": "wamid.bsuid", "from": "US.1349abc", "type": "text",
            "timestamp": "1700", "text": {"body": "Ciao"},
        }]}}]}]})
        message = parsed["messages"][0]
        self.assertEqual(message["from"], "US.1349abc")
        self.assertFalse(message["is_phone"])

    def test_media_and_caption(self):
        parsed = wa_cloud.parse_webhook({"entry": [{"changes": [{"value": {"messages": [{
            "id": "wamid.2", "from": "393331112222", "type": "image",
            "timestamp": "1701", "image": {"id": "media-1", "mime_type": "image/jpeg",
                                           "caption": "Ecco il preventivo"},
        }]}}]}]})
        message = parsed["messages"][0]
        self.assertEqual(message["media_id"], "media-1")
        self.assertEqual(message["text"], "Ecco il preventivo")

    def test_button_reply(self):
        parsed = wa_cloud.parse_webhook({"entry": [{"changes": [{"value": {"messages": [{
            "id": "wamid.3", "from": "39333", "type": "button", "timestamp": "1",
            "button": {"text": "Sì, prenota"},
        }]}}]}]})
        self.assertEqual(parsed["messages"][0]["text"], "Sì, prenota")

    def test_status_with_error(self):
        parsed = wa_cloud.parse_webhook({"entry": [{"changes": [{"value": {"statuses": [{
            "id": "wamid.9", "status": "failed", "recipient_id": "393331112222",
            "timestamp": "1702", "errors": [{"code": 131047, "title": "Re-engagement required"}],
        }]}}]}]})
        self.assertEqual(parsed["statuses"][0]["code"], 131047)
        self.assertEqual(parsed["statuses"][0]["recipient"], "+393331112222")

    def test_malformed_payloads_never_raise(self):
        for payload in (None, {}, {"entry": "x"}, {"entry": [None]},
                        {"entry": [{"changes": [{"value": None}]}]},
                        {"entry": [{"changes": [{"value": {"messages": [None, {}]}}]}]}):
            parsed = wa_cloud.parse_webhook(payload)
            self.assertEqual(parsed, {"messages": [], "statuses": []})


class DedupeTests(TempBase):
    def test_first_time_then_duplicate(self):
        guard = wa_cloud.Dedupe(self.base)
        self.assertTrue(guard.first_time("wamid.1"))
        self.assertFalse(guard.first_time("wamid.1"))
        self.assertFalse(guard.first_time(""))

    def test_persists_across_instances(self):
        wa_cloud.Dedupe(self.base).first_time("wamid.1")
        self.assertFalse(wa_cloud.Dedupe(self.base).first_time("wamid.1"))
        self.assertEqual((self.base / "wa_cloud_seen.json").stat().st_mode & 0o777, 0o600)

    def test_limit_keeps_recent(self):
        guard = wa_cloud.Dedupe(self.base, limit=2)
        for key in ("a", "b", "c"):
            guard.first_time(key)
        self.assertFalse(guard.first_time("c"))
        self.assertTrue(guard.first_time("a"))

    def test_seen_and_remember_are_two_phase(self):
        guard = wa_cloud.Dedupe(self.base)
        self.assertFalse(guard.seen("wamid.x"))
        guard.remember("wamid.x")
        self.assertTrue(guard.seen("wamid.x"))
        self.assertFalse(guard.first_time("wamid.x"))


class ChunkTests(unittest.TestCase):
    def test_respects_meta_limit(self):
        parts = wa_cloud._chunks("parola " * 2000)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(len(part) <= wa_cloud.MAX_TEXT for part in parts))
        self.assertEqual(" ".join(parts).replace("  ", " ").count("parola"), 2000)

    def test_empty_and_single(self):
        self.assertEqual(wa_cloud._chunks(""), [])
        self.assertEqual(wa_cloud._chunks("  ciao  "), ["ciao"])

    def test_long_word_is_split(self):
        parts = wa_cloud._chunks("x" * 9000)
        self.assertEqual([len(part) for part in parts], [4096, 4096, 808])

    def test_absurd_message_is_rejected_before_sending(self):
        with self.assertRaises(ValueError):
            wa_cloud.send_text("+393331112222", "x" * (wa_cloud.MAX_TEXT * 21),
                               token="t", phone_id="1", transport=lambda *_: (200, "{}"))


class SendTests(TempBase):
    def _creds(self) -> None:
        (self.base / "secrets.env").write_text(
            "WHATSAPP_CLOUD_TOKEN=t0ken\nWHATSAPP_PHONE_NUMBER_ID=123\n"
            "WHATSAPP_APP_SECRET=s\nWHATSAPP_VERIFY_TOKEN=v\n",
            encoding="utf-8",
        )

    def test_success_uses_credentials_file(self):
        self._creds()
        calls = []

        def fake(url, headers, payload, timeout):
            calls.append((url, headers, payload))
            return 200, json.dumps({"messages": [{"id": "wamid.out"}]})

        result = wa_cloud.send_text("+39 333 111 2222", "Ciao", base=self.base, transport=fake)
        self.assertTrue(result["ok"])
        self.assertEqual(result["messages"], ["wamid.out"])
        self.assertEqual(calls[0][0], "https://graph.facebook.com/v23.0/123/messages")
        self.assertEqual(calls[0][1]["Authorization"], "Bearer t0ken")
        self.assertEqual(calls[0][2]["to"], "393331112222")
        self.assertEqual(calls[0][2]["text"]["body"], "Ciao")

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            wa_cloud.send_text("12", "ciao", token="t", phone_id="1")
        with self.assertRaises(ValueError):
            wa_cloud.send_text("+393331112222", "   ", token="t", phone_id="1")

    def test_retry_then_success(self):
        attempts = {"n": 0}

        def flaky(url, headers, payload, timeout):
            attempts["n"] += 1
            if attempts["n"] == 1:
                return 500, ""
            return 200, json.dumps({"messages": [{"id": "wamid.ok"}]})

        result = wa_cloud.send_text("+393331112222", "ciao", token="t", phone_id="1",
                                    retries=1, retry_delay=0, transport=flaky)
        self.assertTrue(result["ok"], result)
        self.assertEqual(attempts["n"], 2)

    def test_server_error_stops_after_retries(self):
        attempts = {"n": 0}

        def down(url, headers, payload, timeout):
            attempts["n"] += 1
            return 503, ""

        result = wa_cloud.send_text("+393331112222", "ciao", token="t", phone_id="1",
                                    retries=2, retry_delay=0, transport=down)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "server_error")
        self.assertEqual(attempts["n"], 3)

    def test_outside_window_is_reported(self):
        result = wa_cloud.send_text(
            "+393331112222", "ciao", token="t", phone_id="1", retries=0,
            transport=lambda *_: (400, json.dumps(
                {"error": {"code": 131047, "message": "Re-engagement required"}})),
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "outside_window")
        self.assertEqual(result["code"], 131047)

    def test_invalid_token_and_rate_limit(self):
        invalid = wa_cloud.send_text(
            "+393331112222", "ciao", token="t", phone_id="1", retries=0,
            transport=lambda *_: (401, json.dumps({"error": {"code": 190, "message": "bad"}})))
        self.assertEqual(invalid["reason"], "token_invalid")
        limited = wa_cloud.send_text(
            "+393331112222", "ciao", token="t", phone_id="1", retries=0,
            transport=lambda *_: (429, ""))
        self.assertEqual(limited["reason"], "rate_limited")

    def test_missing_credentials_raises_names(self):
        with self.assertRaises(ValueError) as ctx:
            wa_cloud.send_text("+393331112222", "ciao", base=self.base,
                               transport=lambda *_: (200, "{}"))
        self.assertIn("WHATSAPP_CLOUD_TOKEN", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
