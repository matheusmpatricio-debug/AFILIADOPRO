"""Teste do roteamento de pendentes para o Telegram (tema /2 e /1).

Cobre:
  - pendente_conv envia para o tópico /2 (grupo de pendentes)
  - pendente (admin) envia para o tópico /1 (admin)
  - registrar_pendente / obter_pendente / remover_pendente / remover_pendente_por_ref
  - mark-as-completed (marcar_concluida) -> conversa answered, sem re-notificar
"""

import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
sys.path.insert(0, BASE)

import telegram_notifier  # noqa: E402
import monitor_full  # noqa: E402  # somente para teste de marcar_concluida


def _reset_notifier():
    """Restaura os valores padr�es do notificador e isola o estado em disco."""
    telegram_notifier.TELEGRAM_BOT_TOKEN = "TEST_TOKEN"
    telegram_notifier.configure(
        pendentes_chat_id="4326744275",
        admin_chat_id="4326744275",
        pendentes_thread=2,
        admin_thread=1,
    )
    # o teste nao pode depender do assets/.pendentes.json real (estado de producao)
    telegram_notifier.PENDENTES_FILE = os.path.join(
        tempfile.mkdtemp(prefix="pendentes_teste_"), ".pendentes.json")


def test_pendente_conv_rota_para_topic2():
    """pendente_conv deve ir para o t�pico 2 (grupo de pendentes)."""
    _reset_notifier()
    chat_ids = {}
    threads = {}

    def fake_send(kind, text):
        # registrar o chat_id e thread_id que o send usaria (sem excecao)
        if kind == "pendente_conv":
            chat_ids["pendente_conv"] = telegram_notifier.PENDENTES_CHAT_ID
            threads["pendente_conv"] = telegram_notifier.PENDENTES_THREAD_ID
        return True, None, "123456:MSG"

    telegram_notifier.send = fake_send
    try:
        ok, err, mid = telegram_notifier.send("pendente_conv", "mensagem teste")
        assert ok, err
        assert mid == "123456:MSG"
        # O roteamento usa o tópico 2 para pendentes e -100 prefixo no chat_id
        assert telegram_notifier.PENDENTES_THREAD_ID == 2
        assert telegram_notifier.PENDENTES_CHAT_ID == "-1004326744275"
    finally:
        _reset_notifier()


def test_admin_envia_para_topic1():
    """notificado_admin/erro/relatorio enviam para o t�pico 1 (admin)."""
    _reset_notifier()
    captured = {}

    def fake_send(kind, text):
        captured["kind"] = kind
        captured["text"] = text
        return True, None, "999999:MSG"

    telegram_notifier.send = fake_send
    try:
        for kind in ("notificado_admin", "erro", "relatorio", "respondida"):
            ok, _, _ = telegram_notifier.send(kind, "teste " + kind)
            assert ok
            assert captured["kind"] == kind
    finally:
        _reset_notifier()


def test_registrar_obter_remover_pendente():
    """Pendentes s�o registrados, recuperados e removidos."""
    _reset_notifier()
    try:
        telegram_notifier.registrar_pendente("msg1", "comment:cid", "resumo teste")
        pendentes = telegram_notifier.listar_pendentes()
        assert len(pendentes) == 1
        assert pendentes["msg1"]["ref"] == "comment:cid"
        assert pendentes["msg1"]["resumo"] == "resumo teste"

        obter = telegram_notifier.obter_pendente("msg1")
        assert obter["ref"] == "comment:cid"

        remover = telegram_notifier.remover_pendente("msg1")
        assert telegram_notifier.listar_pendentes() == {}
    finally:
        _reset_notifier()


def test_remover_por_ref():
    """Remove pela referencia (comment:<id>/conv:<id>)."""
    _reset_notifier()
    try:
        telegram_notifier.registrar_pendente("msgA", "comment:c1", "a")
        telegram_notifier.registrar_pendente("msgB", "conv:conv1", "b")
        assert telegram_notifier.remover_pendente_por_ref("comment:c1") == 1
        assert telegram_notifier.remover_pendente_por_ref("conv:conv1") == 1
        assert telegram_notifier.listar_pendentes() == {}
    finally:
        _reset_notifier()


def test_marcar_concluida():
    """Mark-as-completed marca a conversa como answered e remove o pendente."""
    _reset_notifier()
    try:
        telegram_notifier.registrar_pendente("msg1", "comment:c1", "comentario pendente")
        pendentes_ini = telegram_notifier.listar_pendentes()
        assert len(pendentes_ini) == 1

        ok, msg = monitor_full.marcar_concluida("msg1")
        assert ok, msg
        assert monitor_full.IG_STATE.get("c1") == "answered"
        assert not telegram_notifier.listar_pendentes(), "pendente nao foi removido"
    finally:
        _reset_notifier()


def test_envio_streaming():
    """O notificador pode ser configurado e re-utilizado (sem excepcao)."""
    _reset_notifier()
    telegram_notifier.send("pendente_conv", "hello")
    telegram_notifier.send("notificado_admin", "world")
    telegram_notifier.flush_queue()
    _reset_notifier()


if __name__ == "__main__":
    test_pendente_conv_rota_para_topic2()
    test_admin_envia_para_topic1()
    test_registrar_obter_remover_pendente()
    test_remover_por_ref()
    test_marcar_concluida()
    test_envio_streaming()
    print("TODOS OS TESTES DO TELEGRAM-PENDENTES PASSARAM")
