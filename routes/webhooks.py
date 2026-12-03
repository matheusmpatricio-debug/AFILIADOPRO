"""Webhooks e automação de comentários Instagram."""
import os
import json
import hmac
import hashlib
import sqlite3
import logging
import requests
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app

webhooks_bp = Blueprint("webhooks", __name__, url_prefix="/webhooks")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, "database", "afiliadopro.db")

# Configurar logging
logger = logging.getLogger(__name__)


def get_db_connection():
    """Cria conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_config():
    """Busca configurações de API do banco."""
    conn = get_db_connection()
    cursor = conn.execute("SELECT * FROM settings WHERE key LIKE 'INSTAGRAM%' OR key LIKE 'META%'")
    settings = {row['key']: row['value'] for row in cursor.fetchall()}
    conn.close()
    return settings


def verify_instagram_webhook(request):
    """Verifica assinatura do webhook do Instagram."""
    signature = request.headers.get('X-Hub-Signature-256')
    if not signature:
        return False

    config = get_config()
    app_secret = config.get('META_APP_SECRET', config.get('INSTAGRAM_APP_SECRET', ''))

    if not app_secret:
        logger.warning("Meta App Secret não configurada")
        return False

    # Calcular hash esperado
    body = request.get_data()
    expected_signature = 'sha256=' + hmac.new(
        app_secret.encode(),
        body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(signature, expected_signature)


def send_dm(ig_user_id, message, ig_access_token):
    """Envia mensagem direta pelo Instagram."""
    url = f"https://graph.facebook.com/v27.0/{ig_user_id}/messages"
    params = {
        'access_token': ig_access_token,
        'message': message
    }

    try:
        response = requests.post(url, params=params)
        result = response.json()

        if response.status_code == 200:
            logger.info(f"DM enviado com sucesso para {ig_user_id}")
            return True, result
        else:
            logger.error(f"Erro ao enviar DM: {result}")
            return False, result
    except Exception as e:
        logger.error(f"Exceção ao enviar DM: {e}")
        return False, {'error': str(e)}


def like_comment(comment_id, ig_access_token):
    """Curtir comentário pelo Instagram Graph API."""
    url = f"https://graph.facebook.com/v27.0/{comment_id}/likes"
    params = {'access_token': ig_access_token}

    try:
        response = requests.post(url, params=params)
        result = response.json()
        return response.status_code == 200, result
    except Exception as e:
        logger.error(f"Erro ao curtir comentário: {e}")
        return False, {'error': str(e)}


def reply_to_comment(comment_id, message, ig_access_token):
    """Responder a um comentário pelo Instagram Graph API."""
    url = f"https://graph.facebook.com/v27.0/{comment_id}/replies"
    params = {
        'access_token': ig_access_token,
        'message': message
    }

    try:
        response = requests.post(url, params=params)
        result = response.json()
        return response.status_code == 200, result
    except Exception as e:
        logger.error(f"Erro ao responder comentário: {e}")
        return False, {'error': str(e)}


def get_comment_owner(comment_id, ig_access_token):
    """Obtém o ID do dono do comentário."""
    url = f"https://graph.facebook.com/v27.0/{comment_id}?fields=from&access_token={ig_access_token}"

    try:
        response = requests.get(url)
        result = response.json()
        if 'from' in result:
            return result['from'].get('id')
        return None
    except Exception as e:
        logger.error(f"Erro ao obter dono do comentário: {e}")
        return None


def process_comment_event(comment_data):
    """Processa evento de comentário recebido pelo webhook."""
    config = get_config()
    ig_access_token = config.get('INSTAGRAM_ACCESS_TOKEN') or config.get('META_ACCESS_TOKEN')

    if not ig_access_token:
        logger.error("Token de acesso Instagram não configurado")
        return None

    comment_id = comment_data.get('id')
    message = comment_data.get('text', '')
    parent_id = comment_data.get('parent_id')
    timestamp = comment_data.get('timestamp')

    # Detectar palavras-chave
    keywords = config.get('AUTO_KEYWORDS', 'QUERO,EU QUERO,LINK,GOSTARIA,QUERO O,MANDA,ME MANDA').split(',')
    has_keyword = any(kw.lower().strip() in message.lower() for kw in keywords)

    # Salvar no banco
    conn = get_db_connection()
    try:
        cursor = conn.execute("""
            INSERT INTO comments (
                comment_id, text, post_id, created_at, replied, dm_sent, keyword_detected
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (comment_id, message, parent_id or 0, timestamp or datetime.now().isoformat(),
              0, 0, 1 if has_keyword else 0))
        comment_db_id = cursor.lastrowid
        conn.commit()
        conn.close()

        logger.info(f"Comentário {comment_id} salvo com ID {comment_db_id}")

        # Se tiver palavras-chave, acionar resposta automática
        if has_keyword:
            trigger_auto_reply(comment_db_id, ig_access_token, message)

        return comment_db_id
    except Exception as e:
        logger.error(f"Erro ao salvar comentário: {e}")
        conn.close()
        return None


def trigger_auto_reply(comment_db_id, ig_access_token, message):
    """Aciona resposta automática para comentário."""
    conn = get_db_connection()

    # Buscar detalhes do comentário
    cursor = conn.execute("SELECT * FROM comments WHERE id = ?", (comment_db_id,))
    comment = cursor.fetchone()

    if not comment:
        return

    # Obter configurações da tabela settings
    cursor = conn.execute("SELECT key, value FROM settings WHERE key LIKE 'AUTO_%'")
    config_rows = {row['key']: row['value'] for row in cursor.fetchall()}

    auto_enabled = config_rows.get('AUTO_RESPONDER_ENABLED', '0')
    if auto_enabled != '1':
        conn.close()
        return

    keywords = config_rows.get('AUTO_KEYWORDS', 'QUERO,EU QUERO,LINK,GOSTARIA,QUERO O,MANDA,ME MANDA').split(',')
    has_keyword = any(kw.lower().strip() in message.lower() for kw in keywords)

    if not has_keyword:
        conn.close()
        return

    # Obter ID do dono do comentário
    comment_owner = get_comment_owner(comment['comment_id'], ig_access_token)

    if comment_owner:
        # Enviar DM primeiro
        private_reply_msg = config_rows.get('AUTO_PRIVATE_REPLIES', "Te mandei o link no direct! 🚀")
        success, _ = send_dm(comment_owner, private_reply_msg, ig_access_token)

        if success:
            # Curtir o comentário
            like_comment(comment['comment_id'], ig_access_token)

            # Atualizar status no banco
            public_reply = config_rows.get('AUTO_PUBLIC_RESPONSES', "Link no direct! 💜")
            conn.execute(
                "UPDATE comments SET replied = 1, dm_sent = 1, reply_text = ?, sent_at = ? WHERE id = ?",
                (public_reply, datetime.now().isoformat(), comment_db_id)
            )
            conn.commit()
            conn.close()

            logger.info(f"Resposta automática enviada para comentário {comment_db_id}")
        else:
            conn.close()
    else:
        conn.close()


# Webhook verification endpoint (GET for verification)
@webhooks_bp.route("/instagram", methods=["GET"])
def instagram_verify():
    """Endpoint de verificação do webhook do Instagram."""
    mode = request.args.get('hub.mode')
    token = request.args.get('hub.verify_token')
    challenge = request.args.get('hub.challenge')

    config = get_config()
    verify_token = config.get('META_VERIFY_TOKEN', os.environ.get('META_VERIFY_TOKEN', 'afiliadopro_webhook'))

    if mode and token:
        if mode == 'subscribe' and token == verify_token:
            logger.info("Webhook do Instagram verificado com sucesso")
            return challenge, 200
        else:
            logger.warning("Falha na verificação do webhook")
            return 'Forbidden', 403

    return 'Bad Request', 400


# Webhook event endpoint (POST for events)
@webhooks_bp.route("/instagram", methods=["POST"])
def instagram_events():
    """Endpoint de recebimento de eventos do Instagram."""
    # Verificar assinatura
    if not verify_instagram_webhook(request):
        logger.warning("Assinatura do webhook inválida")
        return 'Forbidden', 403

    # Parse payload
    try:
        payload = request.get_json()
        logger.info(f"Payload recebido: {json.dumps(payload, indent=2)}")

        # Processar mudanças
        if 'entry' in payload:
            for entry in payload['entry']:
                for change in entry.get('changes', []):
                    field = change.get('field')
                    value = change.get('value', {})

                    if field == 'comments':
                        # Processar comentário novo
                        if value.get('item') == 'comment':
                            process_comment_event(value)

                    elif field == 'mentions':
                        # Processar menção
                        logger.info(f"Menção recebida: {json.dumps(value)}")

        return 'OK', 200

    except Exception as e:
        logger.error(f"Erro ao processar webhook: {e}")
        return 'Error', 500


# Settings endpoint for Instagram credentials
@webhooks_bp.route("/instagram/settings", methods=["GET", "POST"])
def instagram_settings():
    """Configurações de integração Instagram."""
    if request.method == "POST":
        data = request.get_json() or {}

        conn = get_db_connection()
        try:
            # Atualizar/OU criar tabela de settings
            conn.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)

            settings_to_save = [
                ('META_ACCESS_TOKEN', data.get('access_token')),
                ('META_APP_SECRET', data.get('app_secret')),
                ('META_VERIFY_TOKEN', data.get('verify_token', 'afiliadopro_webhook')),
                ('META_PAGE_ID', data.get('page_id')),
                ('INSTAGRAM_BUSINESS_ID', data.get('instagram_business_id')),
                ('FACEBOOK_PAGE_ID', data.get('page_id')),
            ]

            for key, value in settings_to_save:
                if value:
                    conn.execute("""
                        INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)
                    """, (key, value))

            conn.commit()
            conn.close()

            return jsonify({'success': True, 'message': 'Configurações salvas com sucesso'})

        except Exception as e:
            logger.error(f"Erro ao salvar configurações: {e}")
            conn.close()
            return jsonify({'success': False, 'error': str(e)}), 500

    # GET - retornar configurações atuais
    config = get_config()
    return jsonify({
        'access_token': config.get('INSTAGRAM_ACCESS_TOKEN') or config.get('META_ACCESS_TOKEN'),
        'app_secret': config.get('META_APP_SECRET') or config.get('INSTAGRAM_APP_SECRET'),
        'verify_token': config.get('META_VERIFY_TOKEN', 'afiliadopro_webhook'),
        'page_id': config.get('META_PAGE_ID') or config.get('FACEBOOK_PAGE_ID'),
        'instagram_business_id': config.get('INSTAGRAM_BUSINESS_ID'),
    })


# Endpoint para testar conexão
@webhooks_bp.route("/instagram/test", methods=["POST"])
def test_connection():
    """Testa conexão com Instagram Graph API."""
    config = get_config()
    ig_access_token = config.get('INSTAGRAM_ACCESS_TOKEN') or config.get('META_ACCESS_TOKEN')

    if not ig_access_token:
        return jsonify({
            'success': False,
            'error': 'Token de acesso não configurado'
        }), 400

    try:
        url = f"https://graph.facebook.com/v27.0/me?access_token={ig_access_token}"
        response = requests.get(url)

        if response.status_code == 200:
            data = response.json()
            return jsonify({
                'success': True,
                'id': data.get('id'),
                'name': data.get('name')
            })
        else:
            return jsonify({
                'success': False,
                'error': f"API retornou status {response.status_code}",
                'details': response.json()
            }), 400

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# Endpoint para listar comentários pendentes
@webhooks_bp.route("/comments/pending", methods=["GET"])
def get_pending_comments():
    """Retorna lista de comentários pendentes."""
    conn = get_db_connection()
    cursor = conn.execute("""
        SELECT * FROM comments
        WHERE replied = 0 AND dm_sent = 0
        ORDER BY created_at DESC
        LIMIT 50
    """)
    comments = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return jsonify({'comments': comments})


# Endpoint para marcar comentário como processado
@webhooks_bp.route("/comments/<int:comment_id>/process", methods=["POST"])
def process_comment_manual(comment_id):
    """Processa um comentário manualmente."""
    data = request.get_json() or {}
    action = data.get('action', 'reply')  # reply, ignore, skip

    conn = get_db_connection()

    config = get_config()
    ig_access_token = config.get('INSTAGRAM_ACCESS_TOKEN') or config.get('META_ACCESS_TOKEN')

    cursor = conn.execute("SELECT * FROM comments WHERE id = ?", (comment_id,))
    comment = cursor.fetchone()

    if not comment:
        conn.close()
        return jsonify({'success': False, 'error': 'Comentário não encontrado'}), 404

    if action == 'reply' and comment['comment_id']:
        # Enviar DM e marcar como respondido
        comment_owner = get_comment_owner(comment['comment_id'], ig_access_token)

        if comment_owner:
            success, _ = send_dm(comment_owner, data.get('message', 'Link no direct! 💜'), ig_access_token)

            if success:
                # Curtir
                like_comment(comment['comment_id'], ig_access_token)

                # Atualizar status
                conn.execute(
                    "UPDATE comments SET replied = 1, dm_sent = 1, reply_text = ?, sent_at = ? WHERE id = ?",
                    (data.get('message', ''), datetime.now().isoformat(), comment_id)
                )
                conn.commit()
                conn.close()

                return jsonify({'success': True, 'action': 'sent'})

    elif action == 'ignore':
        conn.execute("UPDATE comments SET replied = 1, dm_sent = 1 WHERE id = ?", (comment_id,))

    elif action == 'skip':
        conn.execute("UPDATE comments SET skipped = 1 WHERE id = ?", (comment_id,))

    conn.commit()
    conn.close()

    return jsonify({'success': True, 'action': action})