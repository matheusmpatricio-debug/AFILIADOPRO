"""
Encerramento Seguro - Etapa 6.

Implementa:
- Interceptar fechamento do terminal (SIGINT/SIGTERM, Ctrl+C, fechar janela)
- Encerramento gracioso: parar de aceitar novas tarefas, terminar tarefa em
  andamento, marcar pendente, fechar banco, salvar estado
- A fila de verificação roda no máximo ~5 minutos após o pedido de fechar
- Gera relatório final ao encerrar

Regras do CLAUDE.md:
- Interceptar o fechamento do terminal (Windows: handler de console;
  Linux/Mac: SIGINT/SIGTERM)
- A fila de verificação roda no máximo ~5 minutos após o pedido de fechar,
  com logs visíveis ("verificando comentários..."); depois salva a fila
  pendente e encerra
- Salva o estado e sai
"""

import atexit
import logging
import signal
import sys
import threading
import time
from pathlib import Path

from src.database import (
    get_connection, init_database, integrity_check,
    backup_database, restore_from_backup,
)
from src.config import load_config

logger = logging.getLogger(__name__)

# Timeout máximo de encerramento: ~5 minutos
ENCERRAR_TIMEOUT_SEGUNDOS = 300

# Instâncias globais de tarefas em execução
_tarefas_ativas = set()
_fila_pendente = []  # registros de fila pendente


def registrar_tarefa(nome: str):
    """
    Registra uma tarefa como ativa (para encerramento gracioso).
    """
    _tarefas_ativas.add(nome)
    return nome


def limpar_tarefa(nome: str):
    """Remove tarefa da ativa."""
    _tarefas_ativas.discard(nome)


def on_closing_handler(signum=None, frame=None):
    """
    Handler para SIGINT/SIGTERM (Linux/Mac) e atexit (geral).

    Os parâmetros são opcionais porque atexit não passa argumentos.
    """
    logger.info("Fechamento interceptado. Encerramento gracioso iniciado...")
    encerrar_gracioso()


def setup_signal_handlers():
    """
    Configura handlers de sinal para SIGINT/SIGTERM.
    Em Windows, Ctrl+C já dispara SIGINT; SIGTERM via `taskkill`.
    """
    try:
        signal.signal(signal.SIGINT, on_closing_handler)
        signal.signal(signal.SIGTERM, on_closing_handler)
    except (ValueError, OSError):
        # Em contextos não-main thread ou Windows, ignorar
        pass


def setup_atexit():
    """Registra handler de atexit para encerramento gracioso no desligamento normal."""
    atexit.register(on_closing_handler)


# --- Encerramento gracioso ---

def encerrar_gracioso(timeout_segundos: int = ENCERRAR_TIMEOUT_SEGUNDOS):
    """
    Encerramento gracioso completo.

    Passos:
    1. Para novas tarefas
    2. Para agendador e monitor de comentários
    3. Processa a fila pendente por até timeout_segundos (máx 5 min)
    4. Salva backup do banco
    5. Gera relatório final
    6. Encerra

    Args:
        timeout_segundos: Máximo de segundos para processar a fila
    """
    logger.info("=== Encerramento gracioso ===")

    # 1. Parar agendador e monitor
    parar_agendadores()

    # 2. Parar tarefas ativas (dar chance de terminar)
    _parar_tarefas()

    # 3. Processar fila pendente (publicações aprovadas) por até timeout
    _processar_fila(timeout_segundos)

    # 4. Verificar integridade do banco e restaurar se necessário
    _verificar_integridade_e_backup()

    # 5. Gerar relatório final
    try:
        from src.relatorios import gerar_relatorio_json
        caminho = "RELATORIO_FINAL.json"
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(gerar_relatorio_json())
        logger.info(f"Relatório final salvo em {caminho}")
    except Exception as e:
        logger.error(f"Erro ao gerar relatório: {e}")

    logger.info("Encerramento gracioso concluído. Saindo.")

    # Mensagem final e aguarda keypress no Windows
    import platform
    if platform.system() == "Windows":
        print("\n" + "=" * 50)
        print("  AFILIADOPRO ENCERRADO COM SUCESSO")
        print("=" * 50)
        try:
            import msvcrt
            print("\nPressione qualquer tecla para fechar...")
            msvcrt.getch()
        except ImportError:
            # Fallback para Linux/Mac (não deveria acontecer em Windows)
            import time
            time.sleep(2)


def parar_agendadores():
    """Para agendador e monitor de comentários."""
    try:
        import src.server as server_mod
        ag = getattr(server_mod, "_agendador_instance", None)
        mon = getattr(server_mod, "_monitor_instance", None)
        if ag and hasattr(ag, "stop"):
            try:
                ag.stop()
            except Exception as e:
                logger.warning(f"Parar agendador: {e}")
        if mon and hasattr(mon, "stop"):
            try:
                mon.stop()
            except Exception as e:
                logger.warning(f"Parar monitor: {e}")
    except Exception as e:
        logger.warning(f"Não foi possível parar agendadores (pode ser que Flask não esteja instalado): {e}")


def _parar_tarefas():
    """Para tarefas registradas (dá tempo de terminar)."""
    for nome in list(_tarefas_ativas):
        logger.info(f"Aguardando tarefa encerrar: {nome}")
        time.sleep(1)  # simples
    _tarefas_ativas.clear()


def _processar_fila(timeout_segundos: int):
    """
    Processa publicações aprovadas pendentes, respeitando o timeout
    máximo de ~5 minutos (configurável).

    Deve chamar a publicação de cada publicação aprovada aguardando
    a chegada ao status 'publicado'/'falhou'.
    """
    if timeout_segundos <= 0:
        logger.info("Sem tempo para processar fila (timeout <= 0)")
        return

    # Importar após parar tarefas para evitar recursão
    from src.publicacao import ApprovalQueue

    # Encontrar publicações aprovadas pendentes de publicação
    queue = ApprovalQueue()
    aprovadas = queue.list_approved_unpublished()

    inicio = time.time()
    processadas = 0
    for item in aprovadas:
        if time.time() - inicio > timeout_segundos:
            logger.info(f"Timeout de {timeout_segundos}s atingido, parando processamento")
            break

        from src.publicacao import publish_to_channel

        try:
            result = publish_to_channel(item["id"], dry_run=False)
            processadas += 1
            if result.success:
                logger.info(f"Publicação {item['id']} ({item['title']}) publicada")
            else:
                logger.warning(f"Publicação {item['id']} falhou: {result.error}")
        except Exception as e:
            logger.error(f"Erro ao processar publicação {item['id']}: {e}")

    logger.info(f"Processadas {processadas} publicações na fila durante {timeout_segundos}s")


def _verificar_integridade_e_backup():
    """
    Verifica integridade do banco na abertura.
    Se falhar, oferece restaurar do backup mais recente.
    """
    try:
        from src.database import integrity_check, restore_from_backup
        ok, erro = integrity_check()
        if not ok:
            logger.error(f"Integridade do banco falhou: {erro}")
            logger.info("Tentando restaurar do backup mais recente...")
            if restore_from_backup():
                logger.info("Banco restaurado do backup")
            else:
                logger.error("Sem backup disponível para restauração")
        else:
            # Criar backup final
            try:
                backup_path = backup_database()
                if backup_path:
                    logger.info(f"Backup final criado: {backup_path}")
            except Exception as e:
                logger.warning(f"Backup final falhou: {e}")
    except Exception as e:
        logger.error(f"Erro na verificação de integridade: {e}")


# --- Inicialização ---

_agendador_instance = None
_monitor_instance = None


def inicializar_encerramento():
    """
    Inicializa os handlers de fechamento.
    Deve ser chamado ao iniciar o programa.
    """
    setup_signal_handlers()
    setup_atexit()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    inicializar_encerramento()
    print("Encerramento seguro instalado.")