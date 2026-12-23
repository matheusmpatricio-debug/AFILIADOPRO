"""Servidor local da interface web - Etapa 2."""

import logging
import threading
import webbrowser
from pathlib import Path

from flask import Flask, render_template, request, jsonify

from src.database import (
    get_connection, get_unread_notifications,
    insert_product, create_publication, mark_publication_done
)
from src.config import load_config, ensure_config_dir, mask_secrets

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
TEMPLATE_DIR = PROJECT_ROOT / "src" / "templates"
STATIC_DIR = PROJECT_ROOT / "src" / "static"

app = Flask(__name__, template_folder=str(TEMPLATE_DIR), static_folder=str(STATIC_DIR))
app.config["SECRET_KEY"] = "afiliadopro-dev-secret"

# Variáveis globais
_agendador_instance = None
_monitor_instance = None
_encerramento_inicializado = False


def get_stats():
    """Estatísticas rápidas para dashboard."""
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) AS t FROM products").fetchone()["t"]
        pendentes = conn.execute("SELECT COUNT(*) AS t FROM publications WHERE status='pendente'").fetchone()["t"]
        publicadas = conn.execute("SELECT COUNT(*) AS t FROM publications WHERE status='publicado'").fetchone()["t"]
        return {"total": total, "pendentes": pendentes, "publicadas": publicadas}
    finally:
        conn.close()


@app.route("/")
def index():
    cfg = load_config()
    return render_template("index.html", title="AfiliadoPro", config=cfg.settings,
                           stats=get_stats(), notificacoes=get_unread_notifications())


@app.route("/config")
def configuracoes():
    cfg = load_config()
    # Passar UserSettings diretamente (Jinja2 acessa atributos)
    return render_template("config.html", title="Config", config=cfg.settings)


@app.route("/art-editor")
def art_editor():
    tipo = request.args.get("tipo", "feed")

    # Definir modelo baseado no tipo (feed ou stories)
    if tipo == "stories":
        modelo = {
            "placeholder": "Imagem do produto",
            "largura": 1080,
            "altura": 1920,
            "orientacao": "Vertical (9:16)",
        }
    else:  # feed (padrão)
        modelo = {
            "placeholder": "Imagem do produto",
            "largura": 1080,
            "altura": 1080,
            "orientacao": "Quadrado (1:1)",
        }

    return render_template("art_editor.html", title="Editor", tipo=tipo, modelo=modelo)


@app.route("/fila")
def pagina_fila():
    from src.publicacao import ApprovalQueue
    q = ApprovalQueue()
    return render_template("fila.html", title="Fila", pendentes=q.list_pending(),
                           aprovadas=q.list_approved_unpublished())


def create_templates_and_static():
    TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    (STATIC_DIR / "css").mkdir(exist_ok=True)
    (STATIC_DIR / "js").mkdir(exist_ok=True)


def run_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    global _agendador_instance, _monitor_instance, _encerramento_inicializado

    create_templates_and_static()

    # Inicializar agendador
    from src.agendador import Agendador
    _agendador_instance = Agendador()
    _agendador_instance.start()
    logger.info("Agendador iniciado")

    # Inicializar monitor
    from src.monitor import MonitorComentarios
    _monitor_instance = MonitorComentarios()
    _monitor_instance.start()
    logger.info("Monitor iniciado")

    # Verificar token
    if not _encerramento_inicializado:
        from src.encerramento import inicializar_encerramento
        inicializar_encerramento()
        _encerramento_inicializado = True

    logger.info(f"Servidor em http://{host}:{port}")

    if open_browser:
        try:
            webbrowser.open(f"http://{host}:{port}")
        except Exception as e:
            logger.warning(f"Abrir navegador: {e}")

    try:
        app.run(host=host, port=port, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        if _agendador_instance:
            _agendador_instance.stop()
        if _monitor_instance:
            _monitor_instance.stop()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    run_server()