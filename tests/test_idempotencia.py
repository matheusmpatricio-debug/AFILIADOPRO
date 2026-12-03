"""tests/test_idempotencia.py - nao duplicar like/DM/resposta nem notificação."""
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
sys.path.insert(0, BASE)

from skills import comment_responder, instagram_interactions as ig  # noqa: E402


class TestIdempotencia(unittest.TestCase):
    def setUp(self):
        self.chamadas = []
        ig.private_reply = lambda cid, msg: self.chamadas.append(("dm", cid))
        ig.like_comment = lambda cid: self.chamadas.append(("like", cid))
        ig.reply_comment = lambda cid, msg: self.chamadas.append(("reply", cid))
        self.produto = {"title": "T", "affiliate_url": "https://s.shopee.com.br/x"}

    def test_dm_falha_nao_marca_flags(self):
        ig.private_reply = lambda cid, msg: self.chamadas.append(("dm", cid)) or None
        c = {"comment_id": "c1", "text": "Quero!", "username": "x"}
        r = comment_responder.handle(c, self.produto, dry_run=False)
        self.assertFalse(r.get("dm_sent"))
        self.assertFalse(r.get("replied"))
        self.assertEqual(self.chamadas, [("dm", "c1")])

    def test_dm_ok_like_unico(self):
        ig.private_reply = lambda cid, msg: self.chamadas.append(("dm", cid)) or "mid"
        c = {"comment_id": "c2", "text": "Quero!", "username": "x"}
        r = comment_responder.handle(c, self.produto, dry_run=False)
        self.assertEqual(r["dm_sent"], 1)
        likes = [c for c in self.chamadas if c[0] == "like"]
        self.assertEqual(len(likes), 1)

    def test_comentario_antigo_like_unico(self):
        ig.private_reply = lambda cid, msg: "too_old"
        c = {"comment_id": "c3", "text": "Quero!", "username": "x"}
        comment_responder.handle(c, self.produto, dry_run=False)
        likes = [x for x in self.chamadas if x[0] == "like"]
        self.assertEqual(len(likes), 1)

    def test_nao_repete_comentario_respondido(self):
        ig.private_reply = lambda cid, msg: self.chamadas.append(("dm", cid)) or "mid"
        c = {"comment_id": "c4", "text": "Quero!", "username": "x",
             "replied": 1, "dm_sent": 1}
        comment_responder.handle(c, self.produto, dry_run=False)
        self.assertEqual(self.chamadas, [])


if __name__ == "__main__":
    unittest.main()
