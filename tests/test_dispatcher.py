"""tests/test_dispatcher.py - publicacao automatica da fila com publishers mockados.

Nenhum teste publica nada de verdade: os publishers sao sempre mockados e o
banco e temporario. Cobre ordem, intervalo (sem dormir de verdade),
idempotencia, registro de external_post_id e respeito ao DRY_RUN.
"""
import os
import sqlite3
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from core.database_manager import DatabaseManager  # noqa: E402
from core.dispatcher import Dispatcher  # noqa: E402


class DispatcherTestCase(unittest.TestCase):
    """Base: banco temporario com produtos/posts deterministicos."""

    def setUp(self):
        import tempfile
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.db = DatabaseManager(self.path)
        self.sleep_calls = []
        # relogio injetado: nao dorme de verdade nos testes
        self.d = Dispatcher(db=self.db, dry_run=False,
                            sleep_fn=lambda s: self.sleep_calls.append(s))

        self.pids = []
        for i in range(1, 4):
            self.db.upsert_product({
                "marketplace": "SHOPEE", "external_id": f"e{i}",
                "title": f"Produto {i}", "price": 10.0 + i,
                "affiliate_url": f"https://s.shopee.com.br/x{i}",
                "short_code": f"COD{i}",
            })
            self.pids.append(self.db.get_product_id("SHOPEE", f"e{i}"))

        self.artes = []
        for i in range(3):
            art = os.path.join(self.path + f".art{i}.png")
            with open(art, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n")
            self.artes.append(art)

    def tearDown(self):
        self.db.close()
        for suf in ("", ".art0.png", ".art1.png", ".art2.png"):
            try:
                os.remove(self.path + suf)
            except OSError:
                pass

    def _post(self, post_id, product_id, channel="telegram", status="agendado",
              scheduled=None, media=None, external=None, published=None,
              caption=None):
        self.db.save_post({
            "id": post_id, "product_id": product_id, "channel": channel,
            "caption": caption if caption is not None else f"legenda {post_id}",
            "status": status, "media_path": media, "scheduled_at": scheduled,
            "external_post_id": external, "published_at": published,
        })
        return post_id

    def _row(self, post_id):
        r = self.db.conn.execute(
            "SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
        return dict(r)

    def _mock_publisher(self, canal, fn):
        """Substitui `publish` do publisher do canal e restaura ao fim do teste."""
        import importlib
        mod = importlib.import_module(f"skills.{canal}_publisher")
        original = mod.publish
        self.addCleanup(setattr, mod, "publish", original)
        mod.publish = fn


class TestFilaOrdem(DispatcherTestCase):
    def test_ordena_por_scheduled_depois_id(self):
        """Fila vem ordenada por scheduled_at (nulos por ultimo) e id."""
        p16, p17, p18 = self.pids
        self._post(30, p18, scheduled="2026-11-24T12:00:00")
        self._post(10, p16, scheduled="2026-11-24T08:00:00")
        self._post(20, p17, scheduled="2026-11-24T08:00:00")
        ids = [p["id"] for p in self.d.listar_fila()]
        self.assertEqual(ids, [10, 20, 30])

    def test_publicar_fila_na_ordem(self):
        """Os publishers sao chamados na ordem da fila."""
        p16, p17, _ = self.pids
        # midia valida nos dois posts: sem arte o Telegram barra antes do publisher
        self._post(30, p17, scheduled="2026-11-24T12:00:00", media=self.artes[0])
        self._post(10, p16, scheduled="2026-11-24T08:00:00", media=self.artes[1])
        vistos = []

        def fake(product, caption, media, slot):
            vistos.append((product["external_id"], media))
            return {"status": "publicado", "message_id": "m-" + str(len(vistos))}

        self._mock_publisher("telegram", fake)
        res = self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual([v[0] for v in vistos], ["e1", "e2"])
        self.assertEqual([r["id"] for r in res], [10, 30])

    def test_intervalo_entre_posts_e_nao_apos_o_ultimo(self):
        """O intervalo e aplicado entre posts, nunca apos o ultimo."""
        p16, p17, p18 = self.pids
        self._post(10, p16, scheduled="2026-11-24T08:00:00")
        self._post(20, p17, scheduled="2026-11-24T09:00:00")
        self._post(30, p18, scheduled="2026-11-24T10:00:00")
        self._mock_publisher("telegram",
                             lambda *a: {"status": "publicado", "message_id": "m"})
        self.d.publicar_fila(intervalo_seg=600)
        self.assertEqual(self.sleep_calls, [600, 600])

    def test_intervalo_zero_nao_dorme(self):
        p16, p17, _ = self.pids
        self._post(10, p16, scheduled="2026-11-24T08:00:00")
        self._post(20, p17, scheduled="2026-11-24T09:00:00")
        self._mock_publisher("telegram",
                             lambda *a: {"status": "publicado", "message_id": "m"})
        self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual(self.sleep_calls, [])


class TestIdempotencia(DispatcherTestCase):
    def test_nao_republica_quem_ja_publicou(self):
        p16, p17, _ = self.pids
        self._post(10, p16, status="publicado", external="ext10",
                   published="2026-11-20 10:00:00")
        self._post(20, p17, scheduled="2026-11-24T09:00:00", media=self.artes[0])
        chamado = []
        self._mock_publisher("telegram",
                             lambda *a: chamado.append(a) or {"status": "publicado",
                                                             "message_id": "m"})
        res = self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual([r["id"] for r in res], [20])
        self.assertEqual(len(chamado), 1)

    def test_nao_republica_quem_tem_external_post_id(self):
        """external_post_id preenchido tambem impede republicacao."""
        p16, _, _ = self.pids
        self._post(10, p16, status="agendado", external="ext10",
                   scheduled="2026-11-24T09:00:00")
        self.assertEqual(self.d.listar_fila(), [])

    def test_publicar_um_marca_external_e_published_at(self):
        p16, _, _ = self.pids
        self._post(10, p16, scheduled="2026-11-24T09:00:00", media=self.artes[0])
        self._mock_publisher("telegram",
                             lambda *a: {"status": "publicado", "message_id": "msg-42"})
        res = self.d.publicar_um(self.d.listar_fila()[0])
        row = self._row(10)
        self.assertEqual(res["status"], "publicado")
        self.assertEqual(row["external_post_id"], "msg-42")
        self.assertEqual(row["status"], "publicado")
        self.assertIsNotNone(row["published_at"])

    def test_reexecutar_apos_sucesso_nao_publica_de_novo(self):
        p16, _, _ = self.pids
        self._post(10, p16, scheduled="2026-11-24T09:00:00", media=self.artes[0])
        calls = []
        self._mock_publisher("telegram",
                             lambda *a: calls.append(a) or {"status": "publicado",
                                                            "message_id": "m"})
        self.d.publicar_fila(intervalo_seg=0)
        self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual(len(calls), 1)


class TestDryRun(DispatcherTestCase):
    def setUp(self):
        super().setUp()
        # mesmo cenario, agora em DRY_RUN
        self.d = Dispatcher(db=self.db, dry_run=True,
                            sleep_fn=lambda s: self.sleep_calls.append(s))
        p16, p17, _ = self.pids
        # em DRY_RUN o publisher nem e chamado; midia aqui e irrelevante,
        # mas mantemos o cenario realista (arte presente)
        self._post(10, p16, scheduled="2026-11-24T08:00:00", media=self.artes[0])
        self._post(20, p17, scheduled="2026-11-24T09:00:00", media=self.artes[1])

    def test_dry_run_nao_publica_nem_grava_external(self):
        chamado = []
        self._mock_publisher("telegram",
                             lambda *a: chamado.append(a) or {"status": "publicado",
                                                             "message_id": "m"})
        res = self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual(chamado, [], "DRY_RUN nao deve chamar o publisher real")
        self.assertTrue(all(r["status"] == "agendado" for r in res))
        for pid in (10, 20):
            row = self._row(pid)
            self.assertEqual(row["status"], "agendado")
            self.assertIsNone(row["external_post_id"])

    def test_dry_run_default_vem_de_settings(self):
        """Sem dry_run explícito, o valor de settings manda."""
        d = Dispatcher(db=self.db, dry_run=None, sleep_fn=self.d.sleep)
        self.assertEqual(d.dry_run, self._settings_dry_run())

    @staticmethod
    def _settings_dry_run():
        from config import SETTINGS
        return bool(SETTINGS["defaults"]["dry_run"])


class TestErrosECanais(DispatcherTestCase):
    def test_telegram_sem_midia_da_erro_claro(self):
        """Telegram exige arte; sem media_path o erro e explicito."""
        p16, _, _ = self.pids
        self._post(10, p16, media=None, scheduled="2026-11-24T09:00:00")
        chamado = []
        self._mock_publisher("telegram",
                             lambda *a: chamado.append(a) or {"status": "publicado"})
        res = self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual(res[0]["status"], "erro")
        self.assertIn("media_path", res[0]["error_message"])
        self.assertEqual(chamado, [])
        self.assertEqual(self._row(10)["status"], "erro")

    def test_canal_desabilitado_nao_publica(self):
        p16, _, _ = self.pids
        self._post(10, p16, channel="whatsapp", media=self.artes[0],
                   scheduled="2026-11-24T09:00:00")
        res = self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual(res[0]["status"], "erro")
        self.assertIn("desabilitado", res[0]["error_message"])

    def test_canal_inexistente_nao_publica(self):
        """Canal fora da lista (nem desabilitado) tambem e erro claro."""
        p16, _, _ = self.pids
        self._post(10, p16, channel="tiktok", media=self.artes[0],
                   scheduled="2026-11-24T09:00:00")
        res = self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual(res[0]["status"], "erro")

    def test_excecao_do_publisher_vira_erro_e_nao_propagada(self):
        p16, _, _ = self.pids
        self._post(10, p16, media=self.artes[0], scheduled="2026-11-24T09:00:00")

        def boom(*a):
            raise RuntimeError("API caiu")

        self._mock_publisher("telegram", boom)
        res = self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual(res[0]["status"], "erro")
        self.assertIn("API caiu", res[0]["error_message"])

    def test_publisher_que_responde_erro_registra_status_erro(self):
        p16, _, _ = self.pids
        self._post(10, p16, media=self.artes[0], scheduled="2026-11-24T09:00:00")
        self._mock_publisher("telegram",
                             lambda *a: {"status": "erro",
                                         "error_message": "token invalido"})
        res = self.d.publicar_fila(intervalo_seg=0)
        self.assertEqual(res[0]["status"], "erro")
        self.assertEqual(self._row(10)["error_message"], "token invalido")


class TestRunDue(DispatcherTestCase):
    def _due_ids(self, now):
        return [p["id"] for p in self.d.listar_vencidos(now=now)]

    def test_so_publica_vencidos(self):
        p16, p17, p18 = self.pids
        self._post(10, p16, scheduled="2026-11-24T08:00:00")
        self._post(20, p17, scheduled="2026-11-30T08:00:00")   # futuro
        self._post(30, p18, scheduled=None)                    # sem horario
        now = self._dt("2026-11-25T00:00:00")
        self.assertEqual(self._due_ids(now), [10])

    def test_formato_com_espaco_no_lugar_de_T(self):
        """O banco tem datas nos dois formatos ('T' e espaco); ambos valem."""
        p16, _, _ = self.pids
        self._post(10, p16, scheduled="2026-11-24 08:00")
        now = self._dt("2026-11-25T00:00:00")
        self.assertEqual(self._due_ids(now), [10])

    def test_limite_respeitado(self):
        p16, p17, p18 = self.pids
        self._post(10, p16, scheduled="2026-11-24T08:00:00")
        self._post(20, p17, scheduled="2026-11-24T09:00:00")
        now = self._dt("2026-11-25T00:00:00")
        ids = [p["id"] for p in self.d.listar_vencidos(now=now, limite=1)]
        self.assertEqual(ids, [10])

    def test_run_due_nao_dorme(self):
        """--due nao aplica intervalo: o ritmo e do cron, nao da fila."""
        p16, p17, _ = self.pids
        self._post(10, p16, media=self.artes[0], scheduled="2026-11-24T08:00:00")
        self._post(20, p17, media=self.artes[1], scheduled="2026-11-24T09:00:00")
        self._mock_publisher("telegram",
                             lambda *a: {"status": "publicado", "message_id": "m"})
        # freeze do relogio: os dois posts estao vencidos em 25/11
        self.d.listar_vencidos = lambda post_ids=None, limite=None, now=None: \
            [self._row(10), self._row(20)]
        res = self.d.run_due()
        self.assertEqual([r["status"] for r in res], ["publicado", "publicado"])
        self.assertEqual(self.sleep_calls, [])

    @staticmethod
    def _dt(s):
        from datetime import datetime
        return datetime.fromisoformat(s)


class TestApiFuncional(DispatcherTestCase):
    """As funcoes de modulo usam o banco real: checamos o contrato, nao o efeito."""

    def test_assinaturas_existencia(self):
        import inspect
        from core import dispatcher
        for nome in ("publicar_fila", "run_due"):
            self.assertTrue(callable(getattr(dispatcher, nome)))
        sig = inspect.signature(dispatcher.publicar_fila)
        self.assertIn("intervalo_seg", sig.parameters)
        self.assertIn("dry_run", sig.parameters)

    def test_publicar_fila_com_banco_real_nao_quebra_sem_ids(self):
        """Com banco real e sem ids, devolve lista (fila real e publicavel)."""
        from core.dispatcher import run_due
        # run_due no banco real: nao deve lancar; o conteudo depende do relogio
        res = run_due(dry_run=True)
        self.assertIsInstance(res, list)


class TestCli(DispatcherTestCase):
    def test_cli_now_exige_modo(self):
        from core.dispatcher import main
        with self.assertRaises(SystemExit):
            main([])

    def test_cli_help_lista_modos(self):
        from core.dispatcher import main
        with self.assertRaises(SystemExit) as cm:
            main(["--help"])
        self.assertEqual(cm.exception.code, 0)

    def test_cli_dry_run_com_banco_real_nao_publica(self):
        """CLI --now --dry-run: passa pelo banco real sem publicar nada."""
        from core import dispatcher
        antes = self._snapshot_posts()
        rc = dispatcher.main(["--now", "--dry-run", "--intervalo", "0"])
        depois = self._snapshot_posts()
        # o banco real pode ter posts de outros; aqui só conferimos que rodou
        self.assertIn(rc, (0, 1))
        self.assertEqual(antes, depois)

    def _snapshot_posts(self):
        conn = sqlite3.connect(os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "database", "afiliadopro.db"))
        try:
            rows = conn.execute(
                "SELECT id, status, external_post_id FROM posts ORDER BY id"
            ).fetchall()
            return rows
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
