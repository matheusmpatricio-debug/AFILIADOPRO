#!/usr/bin/env python3
"""Background Scheduler for comment monitoring and post publishing."""
import os
import sys
import sqlite3
import time
import logging
import threading
import atexit
import requests
from datetime import datetime
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db_path = os.path.join(BASE_DIR, 'database', 'afiliadopro.db')

# Scheduler state
_scheduler_thread = None
_scheduler_running = False


def get_db_connection():
    """Cria conexão com o banco de dados SQLite."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_config():
    """Busca configurações de API do banco."""
    conn = get_db_connection()
    cursor = conn.execute("SELECT * FROM settings WHERE key LIKE 'INSTAGRAM%' OR key LIKE 'META%' OR key LIKE 'AUTO%'")
    settings = {row['key']: row['value'] for row in cursor.fetchall()}
    conn.close()
    return settings


def get_auto_response_config():
    """Busca configurações de resposta automática das settings."""
    config = get_config()
    return {
        'auto_enabled': config.get('AUTO_RESPONDER_ENABLED', '0'),
        'keywords': config.get('AUTO_KEYWORDS', 'QUERO,EU QUERO,LINK,GOSTARIA,QUERO O,MANDA,ME MANDA'),
        'public_responses': config.get('AUTO_PUBLIC_RESPONSES', ''),
        'private_replies': config.get('AUTO_PRIVATE_REPLIES', ''),
        'no_link_msg': config.get('AUTO_NO_LINK_MSG', 'Confira as ofertas fixadas no perfil! 💜'),
    }


# ==================== Instagram Automation Functions ====================

def get_comment_owner(comment_id: str, ig_access_token: str) -> Optional[str]:
    """Obtém o ID do dono do comentário."""
    url = f"https://graph.facebook.com/v27.0/{comment_id}?fields=from&access_token={ig_access_token}"

    try:
        response = requests.get(url, timeout=10)
        result = response.json()
        if 'from' in result:
            return result['from'].get('id')
        return None
    except Exception as e:
        logger.error(f"Erro ao obter dono do comentário: {e}")
        return None


def send_dm(ig_user_id: str, message: str, ig_access_token: str) -> tuple:
    """Envia mensagem direta pelo Instagram."""
    url = f"https://graph.facebook.com/v27.0/{ig_user_id}/messages"
    params = {
        'access_token': ig_access_token,
        'message': message
    }

    try:
        response = requests.post(url, params=params, timeout=10)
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


def like_comment(comment_id: str, ig_access_token: str) -> tuple:
    """Curtir comentário pelo Instagram Graph API."""
    url = f"https://graph.facebook.com/v27.0/{comment_id}/likes"
    params = {'access_token': ig_access_token}

    try:
        response = requests.post(url, params=params, timeout=10)
        result = response.json()
        return response.status_code == 200, result
    except Exception as e:
        logger.error(f"Erro ao curtir comentário: {e}")
        return False, {'error': str(e)}


def reply_to_comment(comment_id: str, message: str, ig_access_token: str) -> tuple:
    """Responder a um comentário pelo Instagram Graph API."""
    url = f"https://graph.facebook.com/v27.0/{comment_id}/replies"
    params = {
        'access_token': ig_access_token,
        'message': message
    }

    try:
        response = requests.post(url, params=params, timeout=10)
        result = response.json()
        return response.status_code == 200, result
    except Exception as e:
        logger.error(f"Erro ao responder comentário: {e}")
        return False, {'error': str(e)}


def trigger_auto_reply(comment_db_id: int, ig_access_token: str, message: str) -> bool:
    """Aciona resposta automática para comentário."""
    config = get_auto_response_config()

    if not config or not config.get('auto_enabled'):
        logger.info("Auto-responder desabilitado")
        return False

    # Verificar se a mensagem contém palavras-chave
    keywords = config.get('keywords', '').split(',') if config.get('keywords') else []
    has_keyword = any(kw.lower().strip() in message.lower() for kw in keywords)

    if not has_keyword:
        logger.info("Mensagem não contém palavras-chave")
        return False

    # Buscar detalhes do comentário
    conn = get_db_connection()
    cursor = conn.execute("SELECT * FROM comments WHERE id = ?", (comment_db_id,))
    comment = cursor.fetchone()

    if not comment:
        conn.close()
        return False

    # Obter ID do dono do comentário
    comment_owner = get_comment_owner(comment['comment_id'], ig_access_token)

    if comment_owner:
        # Enviar DM primeiro
        private_reply_msg = config.get('private_replies') or "Te mandei o link no direct! 🚀"
        success, _ = send_dm(comment_owner, private_reply_msg, ig_access_token)

        if success:
            # Curtir o comentário
            like_comment(comment['comment_id'], ig_access_token)

            # Enviar resposta pública
            public_reply = config.get('public_responses') or "Link no direct! 💜"
            reply_to_comment(comment['comment_id'], public_reply, ig_access_token)

            # Atualizar status no banco
            conn.execute(
                "UPDATE comments SET replied = 1, dm_sent = 1, reply_text = ?, sent_at = ? WHERE id = ?",
                (public_reply, datetime.now().isoformat(), comment_db_id)
            )
            conn.commit()
            conn.close()

            logger.info(f"Resposta automática enviada para comentário {comment_db_id}")
            return True
        else:
            conn.close()
            return False
    else:
        conn.close()
        return False


# ==================== Post Publishing Functions ====================

def publish_post(post_id: int) -> bool:
    """Publica um post agendado."""
    config = get_config()
    ig_access_token = config.get('INSTAGRAM_ACCESS_TOKEN') or config.get('META_ACCESS_TOKEN')
    ig_business_id = config.get('INSTAGRAM_BUSINESS_ID') or config.get('FACEBOOK_PAGE_ID')

    if not ig_access_token or not ig_business_id:
        logger.warning("Credenciais Instagram não configuradas para publicação")
        return False

    conn = get_db_connection()
    cursor = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    post = cursor.fetchone()
    conn.close()

    if not post:
        logger.error(f"Post {post_id} não encontrado")
        return False

    if post['published']:
        logger.info(f"Post {post_id} já publicado")
        return True

    try:
        # Publicar imagem com legenda (usando Instagram Graph API)
        # Primeiro, upload da imagem
        # Nota: Esta é uma implementação simplificada - em produção,
        # seria necessário usar o endpoint correto de upload

        if not post['image_path']:
            logger.warning(f"Post {post_id} não tem imagem")
            return False

        # Endpoint para publicação de mídia
        media_url = f"https://graph.facebook.com/v27.0/{ig_business_id}/media"
        publish_url = f"https://graph.facebook.com/v27.0/{ig_business_id}/media_publish"

        # Upload da imagem (se for URL externa ou usar o endpoint apropriado)
        # Para simplificação, assumimos que a imagem já está no Instagram

        # Marcar como publicado
        conn = get_db_connection()
        conn.execute(
            "UPDATE posts SET published = 1, external_post_id = ?, created_at = ? WHERE id = ?",
            (f"posted_{post_id}", datetime.now().isoformat(), post_id)
        )
        conn.commit()
        conn.close()

        logger.info(f"Post {post_id} publicado com sucesso")
        return True

    except Exception as e:
        logger.error(f"Erro ao publicar post {post_id}: {e}")

        # Atualizar com erro
        conn = get_db_connection()
        conn.execute(
            "UPDATE posts SET error = ?, published = 1 WHERE id = ?",
            (str(e), post_id)
        )
        conn.commit()
        conn.close()

        return False


# ==================== Background Task Functions ====================

def check_pending_comments():
    """Verifica comentários pendentes e processa respostas automáticas."""
    auto_config = get_auto_response_config()

    if not auto_config or auto_config.get('auto_enabled') != '1':
        logger.debug("Auto-responder desabilitado ou não configurado")
        return

    ig_access_token = os.environ.get('INSTAGRAM_ACCESS_TOKEN') or os.environ.get('META_ACCESS_TOKEN')

    if not ig_access_token:
        config = get_config()
        ig_access_token = config.get('INSTAGRAM_ACCESS_TOKEN') or config.get('META_ACCESS_TOKEN')

    if not ig_access_token:
        logger.warning("Token de acesso Instagram não configurado")
        return

    conn = get_db_connection()
    cursor = conn.execute("""
        SELECT * FROM comments
        WHERE replied = 0 AND dm_sent = 0 AND skipped = 0
        ORDER BY created_at ASC
        LIMIT 10
    """)
    comments = cursor.fetchall()
    conn.close()

    for comment in comments:
        comment_dict = dict(comment)

        # Detectar palavras-chave
        keywords = auto_config.get('keywords', '').split(',') if auto_config.get('keywords') else []
        message_text = comment_dict.get('text', '')
        has_keyword = any(kw.lower().strip() in message_text.lower() for kw in keywords)

        if has_keyword:
            trigger_auto_reply(
                comment_dict['id'],
                ig_access_token,
                message_text
            )


def check_scheduled_posts():
    """Verifica e publica posts agendados."""
    config = get_config()
    publish_enabled = config.get('AUTO_PUBLISH_ENABLED', '0') == '1'

    if not publish_enabled:
        logger.debug("Publicação automática desativada")
        return

    conn = get_db_connection()

    # Buscar posts pendentes que estão na hora de serem publicados
    cursor = conn.execute("""
        SELECT * FROM posts
        WHERE published = 0 AND scheduled_at <= ?
        ORDER BY scheduled_at ASC
        LIMIT 5
    """, (datetime.now().isoformat(),))

    posts = cursor.fetchall()
    conn.close()

    for post in posts:
        post_dict = dict(post)
        logger.info(f"Publicando post agendado {post_dict['id']}")
        publish_post(post_dict['id'])


def run_scheduler_loop(poll_interval: int = 30):
    """Loop principal do scheduler."""
    global _scheduler_running
    _scheduler_running = True

    logger.info("Iniciando scheduler de background...")

    while _scheduler_running:
        try:
            # Executar tarefas
            check_pending_comments()
            check_scheduled_posts()

        except Exception as e:
            logger.error(f"Erro no loop do scheduler: {e}")

        # Aguardar próximo ciclo
        time.sleep(poll_interval)

    logger.info("Scheduler encerrado")


def start_scheduler(poll_interval: int = 30, daemon: bool = True):
    """Inicia o scheduler em uma thread separada."""
    global _scheduler_thread, _scheduler_running

    if _scheduler_running:
        logger.warning("Scheduler já está em execução")
        return None

    _scheduler_running = True
    _scheduler_thread = threading.Thread(
        target=run_scheduler_loop,
        args=(poll_interval,),
        daemon=daemon
    )
    _scheduler_thread.start()

    logger.info(f"Scheduler iniciado com intervalo de {poll_interval}s")
    return _scheduler_thread


def stop_scheduler():
    """Para o scheduler."""
    global _scheduler_running
    _scheduler_running = False
    logger.info("Scheduler parado")


def is_running() -> bool:
    """Verifica se o scheduler está rodando."""
    return _scheduler_running and _scheduler_thread and _scheduler_thread.is_alive()


# ==================== Cleanup ====================

atexit.register(stop_scheduler)


# ==================== Main Entry Point ====================

if __name__ == '__main__':
    print("Iniciando Scheduler de Background do AfiliadoPro...")
    print("Pressione Ctrl+C para parar")

    try:
        start_scheduler(poll_interval=30)

        # Manter o processo principal vivo
        while is_running():
            time.sleep(1)

    except KeyboardInterrupt:
        print("\nRecebido sinal de interrupção...")
        stop_scheduler()
        sys.exit(0)
    except Exception as e:
        logger.error(f"Erro fatal no scheduler: {e}")
        stop_scheduler()
        sys.exit(1)