#!/usr/bin/env python3
"""
Entry point principal da automação de afiliados.
Inicializa banco, configurações e servidor local.
"""

import argparse
import logging
import sys
import time
from pathlib import Path

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


def ensure_directories() -> bool:
    """Cria diretórios necessários na raiz do projeto."""
    dirs = [
        Path.cwd() / "CONFIG",
        Path.cwd() / "DATABASE",
        Path.cwd() / "TEMP",
        Path.cwd() / "BACKUPS",
    ]
    for d in dirs:
        try:
            d.mkdir(exist_ok=True)
        except Exception as e:
            logger.error(f"Erro ao criar {d}: {e}")
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="AfiliadoPro Desktop - Automação de afiliados"
    )
    parser.add_argument(
        "--init-only",
        action="store_true",
        help="Apenas inicializar banco e pastas, não iniciar servidor"
    )
    parser.add_argument(
        "--test-db",
        action="store_true",
        help="Executar testes do banco de dados"
    )
    parser.add_argument(
        "--backup-and-run",
        action="store_true",
        help="Fazer backup antes de iniciar (usado pelo launcher)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Logging DEBUG"
    )
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    logger.info("=== Iniciando AfiliadoPro Desktop ===")

    # 1. Diretórios
    if not ensure_directories():
        logger.error("Falha ao criar diretórios")
        return 1
    logger.info("Diretórios OK")

    # 2. Banco de dados
    from src.database import (
        init_database, get_database_path, get_schema_version,
        backup_database, get_connection,
        insert_product, create_publication, add_notification
    )

    logger.info(f"Banco: {get_database_path()}")

    if not init_database():
        logger.error("Falha na inicialização do banco")
        return 1

    logger.info(f"Schema versão: {get_schema_version()}")

    # 3. Configurações
    from src.config import load_config, ensure_config_dir
    ensure_config_dir()
    cfg = load_config()
    logger.info("Configurações carregadas")

    # 4. Instalar encerramento seguro (Etapa 6)
    from src.encerramento import inicializar_encerramento
    inicializar_encerramento()
    logger.info("Encerramento seguro instalado")

    if args.init_only:
        logger.info("Inicialização concluída (--init-only)")
        return 0

    if args.test_db:
        logger.info("=== Testes do banco ===")
        conn = get_connection()
        try:
            with conn:
                # Produto (usar ID único para evitar conflito com testes anteriores)
                import time
                test_id = f"test-{int(time.time())}"
                pid = insert_product(
                    conn, source="manual", source_id=test_id,
                    title="Produto de Teste", store="Loja Teste",
                    url="https://exemplo.com/produto",
                    original_price=100.0, current_price=80.0,
                    discount_percent=20.0
                )
                logger.info(f"Produto inserido: ID={pid}")

                # Publicação
                pub_id = create_publication(conn, pid, "feed")
                logger.info(f"Publicação criada: ID={pub_id}")

                # Notificação
                nid = add_notification(conn, "info", "Teste", "Mensagem de teste")
                logger.info(f"Notificação: ID={nid}")
        except Exception as e:
            logger.exception(f"Erro nos testes: {e}")
            return 1
        finally:
            conn.close()

        logger.info("Testes concluídos com sucesso")
        return 0

    # 4. Backup antes de iniciar (fluxo do launcher)
    if args.backup_and_run:
        backup_path = backup_database()
        if backup_path:
            logger.info(f"Backup realizado: {backup_path}")
        else:
            logger.warning("Backup falhou, continuando mesmo assim")

    # 5. Servidor (Etapa 2)
    logger.info("Iniciando servidor local...")

    # Verificar se Flask está instalado
    try:
        import flask  # noqa: F401
    except ImportError:
        logger.warning("Flask não instalado. Executando: python -m venv .venv && .venv\\Scripts\\pip install flask")
        logger.info("Use --init-only ou --test-db para validar esta etapa")
        return 0

    try:
        from src.server import run_server
        run_server()
    except KeyboardInterrupt:
        logger.info("Encerrado pelo usuário (Ctrl+C)")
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
                import time
                time.sleep(2)
        return 0
    except Exception as e:
        logger.exception(f"Erro fatal: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
