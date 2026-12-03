"""skills/post_monitor.py - monitora posts anteriores e revalida o estado do produto.

Execucao:
  - todo 30-60 min (cron) e 10 min antes de cada publicacao;
  - para cada post dos ultimos 30 dias, verifica via API do marketplace:
    disponibilidade e preco (a Shopee Open API nao expoe estoque);
  - grava em price_history e atualiza products.live_status
    (ativo/preco_alterado/removido).

Se o produto SAIR DO AR:
  - Telegram: tenta apagar/editar a mensagem do canal ("Oferta encerrada") e
    remove o botao.
  - Instagram: o Graph API NAO permite apagar/arquivar posts do feed, entao:
    * para de enviar link nos comentarios/DMs;
    * responde novos comentarios informando que a oferta acabou (sugerendo
      produto similar ativo do banco, se houver);
    * envia alerta no Telegram com o link direto e a mensagem
      "Remova manualmente: [link]";
    * tente remover pela API so se a API allow; documente e siga em frente.
  - Marca o post como 'encerrado' no banco.
"""
import os
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

from config import SETTINGS, get_setting
from core.database_manager import DatabaseManager, DB_PATH
from skills import shopee_api

# Limites configuraveis
PRICE_RISE_PCT = get_setting(SETTINGS, "post_monitor.price_rise_pct", 10)
PRICE_FALL_PCT = get_setting(SETTINGS, "post_monitor.price_fall_pct", 5)
MONITOR_WINDOW_DAYS = get_setting(SETTINGS, "post_monitor.window_days", 30)
CHECK_INTERVAL_MIN = get_setting(SETTINGS, "post_monitor.check_interval_min", 30)

TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TG_CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID")
TG_ADMIN_CHAT_ID = os.getenv("TELEGRAM_ADMIN_CHAT_ID")
ML_ACCESS_TOKEN = os.getenv("ML_ACCESS_TOKEN")
DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"

# live_status possiveis (campo unificado usado em todo o monitor)
LIVE_ATIVO = "ativo"
LIVE_SEM_ESTOQUE = "sem_estoque"
LIVE_REMOVIDO = "removido"
LIVE_PRECO_ALTERADO = "preco_alterado"
LIVE_INDISPONIVEL_ML = "indisponivel_ml"
LIVE_INDISPONIVEL_SHOPEE = "indisponivel_shopee"
LIVE_ERRO = "erro"
# status que disparam o fluxo de "sair do ar"
OUT_OF_AIR = (LIVE_SEM_ESTOQUE, LIVE_REMOVIDO, LIVE_PRECO_ALTERADO)


def get_db(db_path=None):
    if db_path is None:
        db_path = DB_PATH
    return DatabaseManager(db_path)


def fetch_posts_to_monitor(db_path=None):
    """Posts publicados nos ultimos N dias que precisam revisao.

    Traz `external_post_id` (id da midia no canal) e `live_status` do produto.
    """
    db = get_db(db_path)
    cutoff = (datetime.now() - timedelta(days=MONITOR_WINDOW_DAYS)).isoformat()
    rows = db.conn.execute(
        "SELECT p.id AS post_id, p.channel, p.status, p.published_at, "
        "p.external_post_id, "
        "pr.id AS product_id, pr.title, pr.price, pr.original_price, "
        "pr.live_status, pr.product_url, pr.marketplace, pr.external_id "
        "FROM posts p JOIN products pr ON pr.id = p.product_id "
        "WHERE p.published_at >= ? AND p.status IN ('publicado','agendado') "
        "ORDER BY p.published_at DESC",
        (cutoff,),
    ).fetchall()
    db.close()
    return rows


def _log(msg, db_path=None):
    db = get_db(db_path)
    try:
        db.log("INFO", "post_monitor", msg)
    finally:
        db.close()
    print("[POST_MONITOR] " + msg, flush=True)


def _record_price_history(product, db_path=None):
    db = get_db(db_path)
    try:
        db.conn.execute(
            "INSERT INTO price_history (product_id, marketplace, price, checked_at) "
            "VALUES (?, ?, ?, ?)",
            (product["id"], product.get("marketplace", "ML"),
             product.get("price"), datetime.now().isoformat()),
        )
        db.conn.commit()
    except Exception as exc:
        _log("erro ao gravar price_history: " + str(exc), db_path)
    finally:
        db.close()


def _to_float(val):
    try:
        return float(str(val).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _item_id_from_product(product):
    """(item_id, shop_id) da Shopee — parse unico em shopee_api.product_ids."""
    return shopee_api.product_ids(product)


def _apply_price(result, product, node):
    """Compara o preco atual da API com o ultimo registrado e define live_status."""
    atual = _to_float(node.get("price"))
    result["price"] = atual
    ultimo = _to_float(product.get("price"))
    if atual is None or not ultimo:
        # oferta localizada, mas sem preco comparavel: nao ha evidencia de mudanca
        result["live_status"] = LIVE_ATIVO
        return
    change = (atual - ultimo) / ultimo * 100
    result["price_change_pct"] = round(change, 2)
    if change >= PRICE_RISE_PCT:
        result["live_status"] = LIVE_PRECO_ALTERADO
        result["alert"] = (
            "PRECO SUBIU %.2f%% -> pausar respostas com link" % change)
    elif change <= -PRICE_FALL_PCT:
        result["live_status"] = LIVE_PRECO_ALTERADO
        result["candidates"] = [
            product.get("title", "produto"),
            "preco caiu %.2f%% -> candidato a republicacao" % change]
    else:
        result["live_status"] = LIVE_ATIVO


def check_product_live(product):
    """Verifica o produto pela API do marketplace e retorna o live_status real.

    Contrato de retorno (dict):
      live_status: ativo | preco_alterado | removido | sem_estoque |
                   indisponivel_ml | indisponivel_shopee | erro
      price: preco atual (quando a API informa) ou None
      price_change_pct: variacao vs. o ultimo preco registrado
      alert / candidates: alertas de variacao relevante
      link_quebrado: product_url ausente em modo real

    A Shopee Open API nao expoe estoque; a ausencia na consulta por itemId e
    tratada como "removido" (mesma acao de saida do ar). ML nao tem API
    publica de afiliados e retorna "indisponivel_ml" (nunca silencio simulado).
    """
    marketplace = str(product.get("marketplace") or "ML").upper()
    result = {
        "live_status": LIVE_ERRO,
        "price": None,
        "price_change_pct": None,
        "alert": None,
        "candidates": None,
        "link_quebrado": False,
    }

    if marketplace == "SHOPEE":
        item_id, shop_id = _item_id_from_product(product)
        if not item_id:
            result["live_status"] = LIVE_INDISPONIVEL_SHOPEE
            result["alert"] = "Shopee: product_url sem itemId; verifique manualmente"
        else:
            api_erro = False
            try:
                node = shopee_api.get_offer_by_item(item_id, shop_id)
            except Exception as exc:
                api_erro = True
                result["live_status"] = LIVE_ERRO
                result["alert"] = "Shopee: erro na API - %s" % exc
                node = None
            if not api_erro:
                if not node:
                    result["live_status"] = LIVE_REMOVIDO
                else:
                    _apply_price(result, product, node)
    else:
        # ML (e outros sem API publica de afiliados): nao simular silencio
        result["live_status"] = LIVE_INDISPONIVEL_ML
        result["alert"] = "ML: sem API oficial de afiliados; live_status indisponivel"

    if not DRY_RUN and not product.get("product_url"):
        result["link_quebrado"] = True
    return result


def handle_out_of_air(product, post, post_id, db_path=None):
    """Estrategia quando o produto saiu do ar nos canais (API oficial)."""
    channel = post.get("channel")
    if DRY_RUN:
        _log("[DRY_RUN] SAIR DO AR - canal=%s title=%s" % (
            channel, product.get("title")))
        return {"status": "encerrado", "note": "simulado (DRY_RUN)"}

    if post_id in (None, ""):
        _log("SAIR DO AR: post_id ausente; nada foi feito")
        return {"status": "erro", "note": "post_id ausente"}

    if channel == "telegram":
        message_id = post.get("external_post_id")
        if message_id in (None, ""):
            # sem id da midia nao ha como apagar/editar; nao tentar com id invalido
            _log("Telegram: external_post_id ausente no post %s; "
                 "nao e possivel apagar/editar a mensagem do canal" % post_id)
        else:
            try:
                payload = {"chat_id": TG_CHANNEL_ID, "message_id": message_id}
                _tg_request("deleteMessage", payload)
                _log("Telegram: mensagem do canal apagada (post " + str(post_id) + ")")
            except Exception as exc:
                _log("Telegram delete falhou, tenta edicao: " + str(exc))
                _tg_request("editMessageText",
                            {"chat_id": TG_CHANNEL_ID,
                             "message_id": message_id,
                             "text": "Oferta encerrada",
                             "parse_mode": "HTML"})

    elif channel == "instagram":
        # Graph API NAO permite apagar/arquivar feed.
        # Estratégia: para de responder link, responde novos comentarios
        # 'oferta acabou' (sugere similar), alerta no Telegram com link do post.
        url = product.get("product_url")
        if not url:
            _log("Instagram: post %s sem product_url; "
                 "alerta de remocao manual nao enviado" % post_id)
        else:
            _log("Instagram: post %s - nao remove (API nao permite); "
                 "alertar admin com link e 'Remova manualmente'. %s" % (post_id, url))
            _tg_request("sendMessage",
                        {"chat_id": TG_ADMIN_CHAT_ID,
                         "text": "Remova manualmente: " + url,
                         "parse_mode": "HTML"})
    else:
        _log("SAIR DO AR: canal %s nao suportado" % channel)

    mark_post_encerrado(post_id, db_path)
    return {"status": "encerrado", "note": "Tratado para " + str(channel)}


def mark_post_encerrado(post_id, db_path=None):
    db = get_db(db_path)
    try:
        db.conn.execute("UPDATE posts SET status='encerrado' WHERE id=?", (post_id,))
        db.conn.commit()
    finally:
        db.close()


def _save_live_status(product, live_status, db_path=None):
    """Persiste o live_status no products (campo unificado)."""
    if product.get("product_id") is None or not live_status:
        return
    db = get_db(db_path)
    try:
        db.conn.execute(
            "UPDATE products SET live_status=?, updated_at=datetime('now') WHERE id=?",
            (live_status, product["product_id"]))
        db.conn.commit()
    except Exception as exc:
        _log("erro ao gravar live_status: " + str(exc), db_path)
    finally:
        db.close()


def _tg_request(method, payload):
    if DRY_RUN:
        return {"status": "dry_run", "method": method, "payload": payload}
    url = "https://api.telegram.org/bot" + TG_TOKEN + "/" + method
    data = urllib.parse.urlencode(payload).encode()
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def run(db_path=None):
    """Roda o monitor (chamado a cada 30-60 min e 10 min antes da publicacao)."""
    _log("Iniciando verificacao de posts publicados (janela %sd)" % MONITOR_WINDOW_DAYS, db_path)
    rows = fetch_posts_to_monitor(db_path)
    checked = 0
    for row in rows:
        post_id = row["post_id"]
        try:
            product = dict(row)
            notes = check_product_live(product)
            live_status = notes.get("live_status")
            if notes.get("alert") or notes.get("candidates"):
                _log("post %s canal=%s title=%s -> live_status=%s alerta=%s" % (
                    post_id, product.get("channel"), product.get("title", "sem titulo"),
                    live_status, notes.get("alert")), db_path)
            if notes.get("alert"):
                _tg_request("sendMessage",
                            {"chat_id": TG_ADMIN_CHAT_ID,
                             "text": "ALERTA: preco subiu - " + str(product.get("title", "")),
                             "parse_mode": "HTML"})
            if notes.get("candidates"):
                _log("  candidato a republicacao: " + str(notes["candidates"]), db_path)
            # historico de preco: usa o preco atual da API quando disponivel
            preco_hist = notes.get("price")
            if preco_hist is None:
                preco_hist = product.get("price")
            if product.get("product_id") and preco_hist is not None:
                _record_price_history({
                    "id": product["product_id"],
                    "marketplace": product.get("marketplace") or "ML",
                    "price": preco_hist,
                }, db_path)
            _save_live_status(product, live_status, db_path)
            if live_status in OUT_OF_AIR:
                handle_out_of_air(product, dict(row), post_id, db_path)
            checked += 1
        except Exception as exc:
            _log("erro no monitor da post %s: %s" % (post_id, exc), db_path)
    return {"monitored": len(rows), "checked": checked}
