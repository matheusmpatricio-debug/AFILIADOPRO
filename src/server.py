"""Servidor local da interface web - Etapa 2."""

import logging
import threading
import webbrowser
from pathlib import Path

from flask import Flask, render_template, request, jsonify

from src.database import (
    get_connection, get_unread_notifications,
    insert_product, create_publication, mark_publication_done,
    count_pending_publications
)
from src.config import load_config, ensure_config_dir, mask_secrets
import os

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


# --- Rotas API ---

@app.route("/api/notificacoes")
def api_notificacoes():
    """Retorna notificações não lidas."""
    notificacoes = get_unread_notifications()
    return jsonify({"success": True, "notificacoes": notificacoes})


@app.route("/api/fila")
def api_fila():
    """Retorna contagem de publicações pendentes."""
    pending_count = count_pending_publications()
    return jsonify({"success": True, "pending": pending_count})


@app.route("/api/encerrar", methods=["POST"])
def api_encerrar():
    """Inicia encerramento gracioso do programa."""
    from src.encerramento import encerrar_gracioso

    def shutdown():
        encerrar_gracioso(timeout_segundos=300)
        os._exit(0)

    thread = threading.Thread(target=shutdown, daemon=True)
    thread.start()
    return jsonify({"ok": True, "mensagem": "Encerrando o programa..."})


# --- Rotas API de contas ---

@app.route("/api/contas", methods=["GET"])
def api_listar_contas():
    """Lista todas as contas."""
    from src.database import get_connection

    conn = get_connection()
    try:
        cursors = conn.execute("SELECT id, tipo, nome, access_token, canal, ativa FROM accounts")
        contas = [dict(row) for row in cursors.fetchall()]
        return jsonify({"success": True, "contas": contas})
    finally:
        conn.close()


@app.route("/api/contas", methods=["POST"])
def api_criar_conta():
    """Cria uma nova conta."""
    from src.database import get_connection

    data = request.get_json() or {}
    tipo = data.get("tipo", "").strip()
    nome = data.get("nome", "").strip()
    access_token = data.get("access_token", "").strip()
    canal = data.get("canal", "").strip()

    if not tipo or not nome:
        return jsonify({"success": False, "error": "Tipo e nome são obrigatórios"}), 400

    conn = get_connection()
    try:
        with conn:
            conn.execute(
                "INSERT INTO accounts (tipo, nome, access_token, canal, ativa) VALUES (?, ?, ?, ?, ?)",
                (tipo, nome, access_token if access_token else None, canal if canal else None, 1),
            )
        return jsonify({"success": True, "message": "Conta adicionada com sucesso"})
    except Exception as e:
        logger.exception("Erro ao criar conta")
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        conn.close()


@app.route("/api/contas/<int:conta_id>", methods=["GET"])
def api_obter_conta(conta_id: int):
    """Oberta dados de uma conta específica."""
    from src.database import get_connection

    conn = get_connection()
    try:
        cursor = conn.execute(
            "SELECT id, tipo, nome, access_token, canal, ativa, configurado_em FROM accounts WHERE id = ?",
            (conta_id,),
        )
        row = cursor.fetchone()
        if row is None:
            return jsonify({"success": False, "error": "Conta não encontrada"}), 404
        return jsonify({"success": True, "conta": dict(row)})
    finally:
        conn.close()


@app.route("/api/contas/<int:conta_id>", methods=["PUT"])
def api_atualizar_conta(conta_id: int):
    """Atualiza uma conta existente."""
    from src.database import get_connection

    data = request.get_json() or {}
    nome = data.get("nome", "").strip()
    access_token = data.get("access_token", "").strip()
    canal = data.get("canal", "").strip()
    ativa = data.get("ativa", True)

    conn = get_connection()
    try:
        with conn:
            conn.execute(
                "UPDATE accounts SET nome = ?, access_token = ?, canal = ?, ativa = ? WHERE id = ?",
                (nome, access_token if access_token else None, canal if canal else None, ativa, conta_id),
            )
        return jsonify({"success": True, "message": "Conta atualizada com sucesso"})
    except Exception as e:
        logger.exception("Erro ao atualizar conta")
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        conn.close()


@app.route("/api/contas/<int:conta_id>", methods=["DELETE"])
def api_excluir_conta(conta_id: int):
    """Exclui uma conta."""
    from src.database import get_connection

    conn = get_connection()
    try:
        with conn:
            conn.execute("DELETE FROM accounts WHERE id = ?", (conta_id,))
        return jsonify({"success": True, "message": "Conta removida com sucesso"})
    except Exception as e:
        logger.exception("Erro ao excluir conta")
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        conn.close()


# --- Rotas de páginas ---

@app.route("/produtos/<section>")
def pagina_produtos(section: str):
    """Página de listagem de produtos por seção."""
    from src.products import search_all_sources, ProductSelector
    from src.database import get_connection
    from src.config import load_config

    cfg = load_config()
    conn = get_connection()

    # Buscar produtos conforme a seção
    if section == "pendentes":
        status_filter = "SELECT * FROM products WHERE id NOT IN (SELECT product_id FROM publications WHERE status = 'publicado')"
        cursor = conn.execute(status_filter)
    elif section == "agendados":
        cursor = conn.execute("""
            SELECT p.* FROM products p
            JOIN publications pub ON p.id = pub.product_id
            WHERE pub.status = 'pendente' ORDER BY pub.scheduled_for
        """)
    elif section == "postados":
        cursor = conn.execute("""
            SELECT p.* FROM products p
            JOIN publications pub ON p.id = pub.product_id
            WHERE pub.status = 'publicado' ORDER BY pub.published_at DESC
        """)
    elif section == "todos":
        cursor = conn.execute("SELECT * FROM products ORDER BY last_seen DESC")
    elif section == "cooldown":
        cursor = conn.execute("""
            SELECT p.* FROM products p
            JOIN publications pub ON p.id = pub.product_id
            WHERE pub.status = 'publicado' AND pub.last_posted_price IS NOT NULL
            ORDER BY pub.published_at DESC
        """)
    elif section == "buscar":
        keyword = request.args.get("q", "")
        if keyword:
            cursor = conn.execute("""
                SELECT * FROM products
                WHERE title LIKE ? OR store LIKE ?
                ORDER BY last_seen DESC
            """, (f"%{keyword}%", f"%{keyword}%"))
        else:
            cursor = conn.execute("SELECT * FROM products ORDER BY last_seen DESC")
    else:
        cursor = conn.execute("SELECT * FROM products ORDER BY last_seen DESC")

    produtos = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return render_template("produtos.html", title=f"Produtos - {section}",
                           produtos=produtos, section=section, cfg=cfg)


@app.route("/cadastro/manual", methods=["GET"])
def cadastro_manual():
    """Página de cadastro manual de produto."""
    return render_template("cadastro_manual.html", title="Cadastro Manual")


@app.route("/api/cadastro/manual", methods=["POST"])
def api_cadastro_manual():
    """
    Endpoint API para cadastro manual de produto.
    Recebe JSON com URL e metadados opcionais.
    Tenta resolver metadados automaticamente.
    """
    data = request.get_json() or {}
    url = data.get("url", "").strip()

    if not url:
        return jsonify({"success": False, "error": "URL é obrigatória"}), 400

    # Validar URL básica
    from urllib.parse import urlparse
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ["http", "https"]:
            return jsonify({"success": False, "error": "URL inválida - use http ou https"}), 400
    except Exception:
        return jsonify({"success": False, "error": "URL inválida"}), 400

    from src.products import prepare_manual_product, add_manual_product, ProductData
    from src.database import get_connection
    import logging
    logger = logging.getLogger(__name__)

    try:
        # Preparar dados (resolve metadados)
        prepare_result = prepare_manual_product(url)

        if not prepare_result.get("success"):
            return jsonify({
                "success": False,
                "error": prepare_result.get("error", "Falha ao preparar produto")
            }), 400

        product_data = prepare_result["product_data"]

        # Criar ProductData e inserir no banco
        product = ProductData(
            source=product_data["source"],
            source_id=product_data["source_id"],
            title=product_data["title"] or "Produto sem título",
            store=product_data["store"] or "Desconhecida",
            url=product_data["url"],
            original_price=product_data.get("original_price"),
            current_price=product_data.get("current_price"),
            discount_percent=product_data.get("discount_percent"),
            image_url=product_data.get("image_url"),
            commission_rate=product_data.get("commission_rate"),
            metadata={"added_manually": True, "url_source": url}
        )

        # Inserir no banco
        conn = get_connection()
        try:
            with conn:
                pid = insert_product(conn, **product.to_dict())
                product.metadata["db_id"] = pid
        finally:
            conn.close()

        return jsonify({
            "success": True,
            "product_id": pid,
            "product_data": product.to_dict(),
            "message": "Produto adicionado com sucesso"
        })
    except Exception as e:
        logger.exception("Erro no cadastro manual via API")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/cadastro/contas")
def cadastro_contas():
    """Página de cadastro de contas."""
    from src.database import get_connection

    conn = get_connection()
    try:
        # Contas de Instagram
        instagram_cursors = conn.execute(
            "SELECT id, nome, access_token, ativa, configurado_em FROM accounts WHERE tipo = 'instagram' ORDER BY nome"
        )
        contas_instagram = [dict(row) for row in instagram_cursors.fetchall()]

        # Contas de Telegram
        telegram_cursors = conn.execute(
            "SELECT id, nome as bot_nome, access_token as bot_token, canal, ativa, configurado_em FROM accounts WHERE tipo = 'telegram' ORDER BY nome"
        )
        contas_telegram = [dict(row) for row in telegram_cursors.fetchall()]

        # APIs de afiliado
        apis_afiliado = []
        for api_type, label in [("shopee", "Shopee"), ("lomadee", "Lomadee"), ("awin", "Awin")]:
            cursors = conn.execute(
                "SELECT id, nome, ativa FROM accounts WHERE tipo = ? ORDER BY nome",
                (api_type,)
            )
            for row in cursors.fetchall():
                apis_afiliado.append({
                    "id": row["id"],
                    "nome": label if row["nome"] is None else row["nome"],
                    "ativa": bool(row["ativa"])
                })

        return render_template("cadastro_contas.html", title="Cadastro de Contas",
                               contas_instagram=contas_instagram,
                               contas_telegram=contas_telegram,
                               apis_afiliado=apis_afiliado)
    finally:
        conn.close()


@app.route("/cadastro/textos")
def cadastro_textos():
    """Página de cadastro de textos."""
    return render_template("cadastro_textos.html", title="Textos")


@app.route("/cadastro/modelo")
def cadastro_modelo():
    """Página de configuração do modelo visual."""
    return render_template("cadastro_modelo.html", title="Modelo Visual")


@app.route("/relatorios/<tipo>")
def pagina_relatorios(tipo: str):
    """Página de relatórios."""
    from src.relatorios import (
        gerar_relatorio_publicacoes,
        gerar_relatorio_engajamento,
        calcular_fila_info
    )

    if tipo == "publicacoes":
        conn = get_connection()
        try:
            dados = gerar_relatorio_publicacoes(conn)
        finally:
            conn.close()
    elif tipo == "comentarios":
        conn = get_connection()
        try:
            dados = gerar_relatorio_engajamento(conn)
        finally:
            conn.close()
    elif tipo == "filas":
        conn = get_connection()
        try:
            dados = calcular_fila_info(conn)
        finally:
            conn.close()
    elif tipo == "cliques":
        dados = {"fontes": [], "total_cliques": 0}
    else:
        dados = {}

    return render_template("relatorios.html", title=f"Relatórios - {tipo}",
                           tipo=tipo, dados=dados)


@app.route("/ajuda/<tipo>")
def pagina_ajuda(tipo: str):
    """Página de ajuda."""
    from src.config import load_config
    cfg = load_config()
    return render_template("ajuda.html", title=f"Ajuda - {tipo}", tipo=tipo, cfg=cfg)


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