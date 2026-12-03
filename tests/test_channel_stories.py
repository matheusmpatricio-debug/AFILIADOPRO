#!/usr/bin/env python3
"""tests/test_channel_stories.py - stories do canal do Telegram (2/dia)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from skills import channel_stories as cs


class TestChannelStories(unittest.TestCase):
    def test_social_proof_returns_tuple(self):
        proof = cs._social_proof()
        self.assertEqual(len(proof), 3)

    def test_generate_caption_contains_link_na_bio(self):
        caption = cs.generate_caption()
        self.assertIn("Link na bio", caption)
        self.assertIn("Prova social", caption)

    def test_run_disabled_when_channel_not_ready(self):
        # Padrao: CHANNEL_PROMO_ENABLED=false -> skill desativada
        status = cs.run()
        self.assertEqual(status["status"], "disabled")

    def test_validate_permissions_handles_dry_run(self):
        # Sem token real nao deve lançar excecao
        result = cs.validate_permissions()
        self.assertIsInstance(result, dict)

    def test_validate_permissions_nao_posta_no_canal(self):
        chamadas = []
        original = (cs.DRY_RUN, cs.TELEGRAM_BOT_TOKEN, cs.TELEGRAM_CHANNEL_ID, cs._tg_request)
        cs.DRY_RUN = False
        cs.TELEGRAM_BOT_TOKEN = "tok"
        cs.TELEGRAM_CHANNEL_ID = "-100"

        def fake(method, payload):
            chamadas.append(method)
            if method == "getMe":
                return {"ok": True, "result": {"id": 123}}
            if method == "getChat":
                return {"ok": True, "result": {"id": -100, "type": "channel"}}
            if method == "getChatMember":
                return {"ok": True, "result": {"status": "administrator",
                                              "can_post_messages": True,
                                              "can_delete_messages": True}}
            return {"ok": False, "description": "metodo inesperado: " + method}

        cs._tg_request = fake
        try:
            res = cs.validate_permissions()
        finally:
            (cs.DRY_RUN, cs.TELEGRAM_BOT_TOKEN, cs.TELEGRAM_CHANNEL_ID, cs._tg_request) = original
        self.assertTrue(res["valido"])
        self.assertNotIn("sendMessage", chamadas)
        self.assertIn("getChatMember", chamadas)

    def test_run_publica_story_quando_habilitado(self):
        original = (cs.CHANNEL_PROMO_ENABLED, cs.TELEGRAM_CHANNEL_USERNAME,
                    cs.DRY_RUN, cs.REMINDER_SENT, cs._send_photo, cs.generate_art)
        envios = []
        cs.CHANNEL_PROMO_ENABLED = True
        cs.TELEGRAM_CHANNEL_USERNAME = "promo_do_dia_ofc"
        cs.DRY_RUN = False
        cs.REMINDER_SENT = True
        cs.generate_art = lambda template, proof: type("A", (), {"save": lambda self, p: None})()

        def fake_send(media_path, caption):
            envios.append((media_path, caption))
            return {"ok": True, "result": {"message_id": 42}}

        cs._send_photo = fake_send
        try:
            res = cs.run()
        finally:
            (cs.CHANNEL_PROMO_ENABLED, cs.TELEGRAM_CHANNEL_USERNAME,
             cs.DRY_RUN, cs.REMINDER_SENT, cs._send_photo, cs.generate_art) = original
        self.assertEqual(res["status"], "publicado")
        self.assertEqual(len(envios), 1)
        self.assertNotIn("[TESTE]", envios[0][1])


if __name__ == "__main__":
    unittest.main()
