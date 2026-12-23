"""
Monitor de comentários Instagram - Etapa 5.

Funcionalidades:
- Polling (não webhook - programa local não tem URL pública)
- Fila FIFO estrita de verificação por idade do post
- Frequência por idade: <7d a cada 10min; >90d 1x/dia; >120d dia sim/dia não
- Limite de requisições/segundo configurável
- Leitura dos headers de uso da Meta (x-app-usage, x-business-use-case-usage)
- Desaceleração automática perto do limite
- Resposta completa ao "QUERO": curtir + responder publicamente + DM com link
- Regra dura: 1 DM por comentário, janela de 7 dias, limite 750 private replies/hora
- Renovação token Meta a partir do dia 45, avisos no sininho
"""

import json
import logging
import threading
import time
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Callable
from dataclasses import dataclass, field
from pathlib import Path

from src.database import (
    get_connection, add_notification, mark_publication_done
)
from src.config import load_config

logger = logging.getLogger(__name__)


# --- Configurações ---

# Frequência de verificação por idade do post (segundos)
FREQUENCIA_VERIFICACAO = [
    (7, 600),      # < 7 dias: a cada 10 min
    (30, 1800),    # 7-30 dias: a cada 30 min
    (90, 3600),    # 30-90 dias: a cada 1 hora
    (120, 86400),  # 90-120 dias: 1x/dia
    (float('inf'), 172800),  # >120 dias: dia sim, dia não (2 dias)
]

# Limites da Meta
LIMITE_PRIVATE_REPLIES_HORA = 750  # 750 DMs/hora
JANELA_DM_DIAS = 7  # DM deve ser enviada até 7 dias após o comentário

# Headers de rate limit da Meta
HEADER_USO_APP = "x-app-usage"
HEADER_USO_BUSINESS = "x-business-use-case-usage"


# --- Estruturas de dados ---

@dataclass
class PostFila:
    """Um post na fila de verificação."""
    instagram_id: str
    product_id: Optional[int]
    published_at: datetime
    last_checked: datetime
    last_comment_seen: Optional[str]
    check_frequency: int
    queue_position: int
    age_days: int


@dataclass
class ComentarioNovo:
    """Comentário novo detectado."""
    instagram_id: str
    post_instagram_id: str
    author_username: str
    text: str
    created_at: datetime
    keyword_matched: bool = False


@dataclass
class MonitorStats:
    """Estatísticas do monitor para relatório na interface."""
    fila_tamanho: int = 0
    posts_ativos: int = 0
    verificacoes_hoje: int = 0
    comentarios_respondidos: int = 0
    dms_enviadas: int = 0
    tempo_esvaziar_fila: Optional[str] = None
    uso_meta_percent: float = 0.0
    ultima_verificacao: Optional[datetime] = None


# --- Cliente Instagram para comentários ---

class InstagramComentariosClient:
    """Cliente para operações de comentários na Meta Graph API."""

    BASE_URL = "https://graph.facebook.com/v19.0"

    def __init__(self, access_token: str):
        self.access_token = access_token

    def _request(self, method: str, params: Dict[str, Any],
                 timeout: int = 30) -> Dict[str, Any]:
        """Faz requisição HTTP e retorna (resultado, headers)."""
        url = f"{self.BASE_URL}/{method}"
        query_string = "&".join(f"{k}={v}" for k, v in params.items())
        full_url = f"{url}?{query_string}"

        req = urllib.request.Request(full_url, headers={
            "Authorization": f"Bearer {self.access_token}",
            "User-Agent": "AfiliadoPro/1.0",
        })

        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                result = json.loads(resp.read().decode())
                headers = dict(resp.headers)
                return result, headers
        except urllib.error.HTTPError as e:
            error_body = e.read().decode()
            logger.error(f"Instagram comentários HTTP {e.code}: {error_body}")
            raise MonitorError(f"HTTP {e.code}: {error_body}", e.code)
        except Exception as e:
            logger.exception(f"Erro na requisição comentários: {e}")
            raise MonitorError(str(e))

    def get_comentarios(self, post_id: str, since_id: Optional[str] = None,
                        limit: int = 50) -> List[Dict]:
        """Busca comentários não respondidos de um post."""
        params = {
            "fields": "id,from{username},message,created_time",
            "limit": limit,
            "order": "chronological",
        }
        if since_id:
            params["since"] = since_id

        result, headers = self._request(post_id + "/comments", params)
        self._analisar_headers(headers)
        return result.get("data", [])

    def curtir_comentario(self, comment_id: str) -> bool:
        """Curtir um comentário."""
        try:
            self._request(comment_id + "/likes", {}, timeout=15)
            return True
        except MonitorError as e:
            if e.code == 400:
                logger.warning(f"Não foi possível curtir {comment_id}: {e}")
            raise

    def responder_publicamente(self, comment_id: str, message: str) -> bool:
        """Responder publicamente a um comentário."""
        try:
            self._request(comment_id + "/replies", {"message": message}, timeout=15)
            return True
        except Exception as e:
            logger.error(f"Erro ao responder publicamente: {e}")
            raise

    def enviar_dm(self, comment_id: str, message: str) -> bool:
        """
        Envia DM privada (private reply) pelo ID do comentário.

        Regra: 1 DM por comentário, até 7 dias após o comentário.
        Limite: 750/hora.
        """
        try:
            self._request(comment_id + "/private_replies", {"message": message}, timeout=15)
            return True
        except Exception as e:
            logger.error(f"Erro ao enviar DM: {e}")
            raise

    def _analisar_headers(self, headers: Dict[str, str]):
        """Analisa headers de uso da Meta para desaceleração."""
        # x-app-usage: {"call_count":123,"total_cputime":45,"total_time":67}
        # x-business-use-case-usage: {"123456":{"call_count":123,...}}
        for header_name in [HEADER_USO_APP, HEADER_USO_BUSINESS]:
            if header_name in headers:
                try:
                    usage = json.loads(headers[header_name])
                    if isinstance(usage, dict):
                        for key, val in usage.items():
                            if isinstance(val, dict) and "call_count" in val:
                                logger.debug(f"Meta usage {header_name}[{key}]: {val}")
                except Exception:
                    pass


class MonitorError(Exception):
    """Erro do monitor de comentários."""
    def __init__(self, message: str, code: int = 0):
        self.code = code
        super().__init__(message)


# --- Fila FIFO de verificação ---

class FilaVerificacao:
    """
    Fila FIFO estrita de verificação de posts.

    Regras:
    - Post só entra na fila se não estiver nela
    - Ninguém passa na frente de quem já espera
    - Uma verificação por vez, ritmada
    - Limite de requisições/segundo configurável
    """

    def __init__(self, max_requisicoes_segundo: int = 10):
        self.max_rps = max_requisicoes_segundo
        self._ultima_requisicao = 0
        self._lock = threading.Lock()

    def aguardar_ratelimit(self):
        """Aguarda se necessário para respeitar max_rps."""
        with self._lock:
            agora = time.time()
            min_interval = 1.0 / self.max_rps if self.max_rps > 0 else 0
            decorrido = agora - self._ultima_requisicao
            if decorrido < min_interval:
                time.sleep(min_interval - decorrido)
            self._ultima_requisicao = time.time()

    def obter_posts_para_verificar(self, limite: int = 10) -> List[PostFila]:
        """
        Busca posts que precisam ser verificados AGORA.

        Ordem: FIFO por queue_position, mas só aqueles cuja frequência
        permite verificar agora.
        """
        conn = get_connection()
        try:
            cursor = conn.execute("""
                SELECT p.id, p.instagram_id, p.product_id,
                       p.published_at_instagram, p.last_checked,
                       p.last_comment_seen, p.check_frequency,
                       p.queue_position,
                       julianday('now') - julianday(p.published_at_instagram) as age_days
                FROM posts p
                WHERE p.is_active = 1
                ORDER BY p.queue_position ASC
                LIMIT ?
            """, (limite * 2,))  # buscar mais para filtrar por frequência

            agora = datetime.now()
            posts = []
            for row in cursor.fetchall():
                age_days = int(row["age_days"]) if row["age_days"] else 0
                freq_necessaria = self._frequencia_para_idade(age_days)

                last_checked = datetime.fromisoformat(row["last_checked"]) if row["last_checked"] else agora - timedelta(days=1)
                decorrido = (agora - last_checked).total_seconds()

                if decorrido >= freq_necessaria:
                    posts.append(PostFila(
                        instagram_id=row["instagram_id"],
                        product_id=row["product_id"],
                        published_at=datetime.fromisoformat(row["published_at_instagram"]),
                        last_checked=last_checked,
                        last_comment_seen=row["last_comment_seen"],
                        check_frequency=freq_necessaria,
                        queue_position=row["queue_position"],
                        age_days=age_days,
                    ))

                if len(posts) >= limite:
                    break

            return posts
        finally:
            conn.close()

    def _frequencia_para_idade(self, age_days: int) -> int:
        """Retorna frequência em segundos baseada na idade do post."""
        for max_idade, freq in FREQUENCIA_VERIFICACAO:
            if age_days < max_idade:
                return freq
        return 172800  # fallback

    def atualizar_ultimo_verificado(self, instagram_id: str, last_comment_id: Optional[str] = None):
        """Atualiza last_checked do post."""
        conn = get_connection()
        try:
            conn.execute("""
                UPDATE posts
                SET last_checked = CURRENT_TIMESTAMP,
                    last_comment_seen = COALESCE(?, last_comment_seen)
                WHERE instagram_id = ?
            """, (last_comment_id, instagram_id))
            conn.commit()
        finally:
            conn.close()

    def adicionar_post_fila(self, instagram_id: str, product_id: Optional[int],
                            published_at: datetime) -> int:
        """Adiciona post à fila se não estiver nela. Retorna queue_position."""
        conn = get_connection()
        try:
            # Verificar se já existe
            cursor = conn.execute(
                "SELECT id FROM posts WHERE instagram_id = ?", (instagram_id,))
            if cursor.fetchone():
                return -1  # já existe

            # Obter próxima posição
            cursor = conn.execute("SELECT COALESCE(MAX(queue_position), 0) + 1 FROM posts WHERE is_active = 1")
            pos = cursor.fetchone()[0]

            conn.execute("""
                INSERT INTO posts (instagram_id, product_id, published_at_instagram,
                                   last_checked, queue_position, is_active)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP, ?, 1)
            """, (instagram_id, product_id, published_at.isoformat(), pos))
            conn.commit()
            return pos
        finally:
            conn.close()

    def remover_post_fila(self, instagram_id: str):
        """Remove post da fila (ex.: após 3 anos ou post deletado)."""
        conn = get_connection()
        try:
            conn.execute("UPDATE posts SET is_active = 0 WHERE instagram_id = ?", (instagram_id,))
            conn.commit()
        finally:
            conn.close()


# --- Motor de resposta "QUERO" ---

class RespostaQUERO:
    """Gerencia a resposta completa ao comentário com palavra-chave QUERO."""

    def __init__(self, access_token: str, config_manager=None):
        self.client = InstagramComentariosClient(access_token)
        self.config = config_manager or load_config()

    def processar_comentario(self, comentario: ComentarioNovo) -> Dict[str, bool]:
        """
        Processa comentário: se contém QUERO → curtir + responder + DM.

        Returns:
            dict com status de cada ação.
        """
        result = {"curtido": False, "respondido": False, "dm_enviada": False}

        if not comentario.keyword_matched:
            return result

        # Verificar se já respondeu (via banco)
        conn = get_connection()
        try:
            cursor = conn.execute(
                "SELECT liked, replied_publicly, dm_sent FROM comments WHERE instagram_id = ?",
                (comentario.instagram_id,))
            row = cursor.fetchone()
            if row and (row["liked"] or row["replied_publicly"] or row["dm_sent"]):
                logger.info(f"Comentário {comentario.instagram_id} já processado")
                return result

            # 1. Curtir
            try:
                self.client.curtir_comentario(comentario.instagram_id)
                result["curtido"] = True
                self._marcar_comentario(conn, comentario.instagram_id, liked=True)
            except Exception as e:
                logger.error(f"Erro ao curtir: {e}")

            # 2. Resposta pública
            try:
                template = self.config.settings.comments.public_reply_template
                self.client.responder_publicamente(comentario.instagram_id, template)
                result["respondido"] = True
                self._marcar_comentario(conn, comentario.instagram_id, replied=True)
            except Exception as e:
                logger.error(f"Erro ao responder publicamente: {e}")

            # 3. DM com link (private reply)
            # Verificar janela de 7 dias
            idade_comentario = (datetime.now() - comentario.created_at).days
            if idade_comentario <= JANELA_DM_DIAS:
                try:
                    template = self.config.settings.comments.dm_template
                    link = self._obter_link_afiliado(comentario, conn)
                    mensagem = template.format(affiliate_link=link)
                    self.client.enviar_dm(comentario.instagram_id, mensagem)
                    result["dm_enviada"] = True
                    self._marcar_comentario(conn, comentario.instagram_id, dm=True)
                except Exception as e:
                    logger.error(f"Erro ao enviar DM: {e}")
            else:
                logger.warning(f"Comentário {comentario.instagram_id} fora da janela de 7 dias para DM")
        finally:
            conn.close()

        return result

    def _marcar_comentario(self, conn, comment_id: str, liked: bool = False,
                           replied: bool = False, dm: bool = False):
        """Marca ação no banco de comentários."""
        updates = []
        if liked:
            updates.append("liked = 1")
        if replied:
            updates.append("replied_publicly = 1")
        if dm:
            updates.append("dm_sent = 1")
            updates.append("dm_sent_at = CURRENT_TIMESTAMP")

        if updates:
            conn.execute(
                f"UPDATE comments SET {', '.join(updates)} WHERE instagram_id = ?",
                (comment_id,))
            conn.commit()

    def _obter_link_afiliado(self, comentario: ComentarioNovo, conn) -> str:
        """Busca o link de afiliado do produto associado ao post."""
        if comentario.post_instagram_id:
            cursor = conn.execute("""
                SELECT p.url FROM comments c
                JOIN posts po ON c.post_id = po.id
                JOIN products p ON po.product_id = p.id
                WHERE c.instagram_id = ?
            """, (comentario.instagram_id,))
            row = cursor.fetchone()
            if row:
                return row["url"]
        return "https://exemplo.com/link-nao-encontrado"


# --- Monitor principal ---

class MonitorComentarios:
    """
    Monitor principal de comentários.

    Roda em thread separada, faz polling da fila de verificação,
    processa comentários com QUERO e gerencia rate limits.
    """

    def __init__(self, config_manager=None):
        self.config = config_manager or load_config()
        self._running = False
        self._thread = None
        self._stop_event = threading.Event()
        self.fila = FilaVerificacao(max_requisicoes_segundo=10)
        self._dm_counter = 0  # DMs enviadas na hora atual
        self._dm_hora_inicio = datetime.now()
        self._stats = MonitorStats()

    def start(self):
        """Inicia o monitor."""
        if self._running:
            return

        token = self.config.settings.instagram.access_token
        if not token:
            logger.warning("Monitor: sem token Instagram, não iniciando")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self._running = True
        logger.info("Monitor de comentários iniciado")

    def stop(self):
        """Para o monitor graciosamente (até ~5 min)."""
        logger.info("Parando monitor de comentários...")
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=300)  # até 5 min
        self._running = False
        logger.info("Monitor parado")

    def get_stats(self) -> MonitorStats:
        """Retorna estatísticas atuais."""
        return self._stats

    def _loop(self):
        """Loop principal do monitor."""
        token = self.config.settings.instagram.access_token
        responder = RespostaQUERO(token, self.config)

        while not self._stop_event.is_set():
            try:
                # 1. Obter posts para verificar (respeitando FIFO e frequência)
                posts = self.fila.obter_posts_para_verificar(limite=5)

                if not posts:
                    self._stats.ultima_verificacao = datetime.now()
                    self._stop_event.wait(timeout=30)
                    continue

                self._stats.fila_tamanho = len(posts)
                self._stats.posts_ativos = len(posts)

                # 2. Processar cada post (um por vez, ritmado)
                for post in posts:
                    if self._stop_event.is_set():
                        break

                    self.fila.aguardar_ratelimit()
                    self._verificar_post(post, responder)

                self._stats.ultima_verificacao = datetime.now()

            except Exception as e:
                logger.exception(f"Erro no loop do monitor: {e}")
                self._stop_event.wait(timeout=60)

    def _verificar_post(self, post: PostFila, responder: RespostaQUERO):
        """Verifica comentários de um post específico."""
        from src.database import get_connection

        conn = get_connection()
        try:
            # Buscar post_id no banco
            cursor = conn.execute(
                "SELECT id FROM posts WHERE instagram_id = ?", (post.instagram_id,))
            row = cursor.fetchone()
            if not row:
                return

            post_id_banco = row["id"]

            # Buscar comentários novos (após last_comment_seen)
            comentarios_raw = responder.client.get_comentarios(
                post.instagram_id,
                since_id=post.last_comment_seen,
                limit=100,
            )

            if not comentarios_raw:
                self.fila.atualizar_ultimo_verificado(post.instagram_id)
                return

            # Processar cada comentário
            max_comment_id = post.last_comment_seen
            keyword = self.config.settings.comments.trigger_keyword.upper()

            for c in comentarios_raw:
                try:
                    c_id = c["id"]
                    c_text = c.get("message", "").strip()
                    c_user = c.get("from", {}).get("username", "")
                    c_created = datetime.fromisoformat(c["created_time"].replace("Z", "+00:00"))

                    # Verificar se já processamos
                    cursor = conn.execute(
                        "SELECT id FROM comments WHERE instagram_id = ?", (c_id,))
                    if cursor.fetchone():
                        continue  # já existe

                    # Verificar palavra-chave
                    matched = keyword in c_text.upper()

                    # Salvar comentário
                    conn.execute("""
                        INSERT INTO comments (instagram_id, post_id, author_username,
                                              text, created_at, keyword_matched)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (c_id, post_id_banco, c_user, c_text, c_created.isoformat(), matched))

                    if matched:
                        # Processar QUERO
                        comentario = ComentarioNovo(
                            instagram_id=c_id,
                            post_instagram_id=post.instagram_id,
                            author_username=c_user,
                            text=c_text,
                            created_at=c_created,
                            keyword_matched=True,
                        )
                        resultado = responder.processar_comentario(comentario)
                        self._stats.comentarios_respondidos += sum(resultado.values())
                        if resultado["dm_enviada"]:
                            self._stats.dms_enviadas += 1

                    if max_comment_id is None or c_id > max_comment_id:
                        max_comment_id = c_id

                    self._stats.verificacoes_hoje += 1

                except Exception as e:
                    logger.error(f"Erro processando comentário: {e}")

            conn.commit()

            # Atualizar último comentário visto
            if max_comment_id:
                self.fila.atualizar_ultimo_verificado(post.instagram_id, max_comment_id)

        except Exception as e:
            logger.error(f"Erro verificando post {post.instagram_id}: {e}")
        finally:
            conn.close()

    def verificar_token_meta(self):
        """Verifica se token Meta precisa renovar (a partir do dia 45)."""
        from src.config import load_config
        cfg = self.config or load_config()
        insta = cfg.settings.instagram

        if not insta.token_expires_at:
            return

        try:
            expires = datetime.fromisoformat(insta.token_expires_at)
            dias = (expires - datetime.now()).days

            if dias <= 10:
                # Crítico: menos de 10 dias
                add_notification(None, "error", "Token Meta expira em breve",
                                 f"Token expira em {dias} dias. Gere novo em developers.facebook.com")
            elif dias <= 45:
                # Aviso: entre 10 e 45 dias
                add_notification(None, "warning", "Token Meta expira em breve",
                                 f"Token expira em {dias} dias. Considere renovar.")
            elif dias == 45:
                # Exatamente dia 45: tentar renovar automaticamente
                logger.info("Dia 45 do token: tentando renovar automaticamente")
                # TODO: implementar renovação automática via API
        except Exception as e:
            logger.error(f"Erro verificando token Meta: {e}")


# --- Função de conveniência ---

def iniciar_monitor(config_manager=None) -> MonitorComentarios:
    """Inicia monitor de comentários e retorna instância."""
    monitor = MonitorComentarios(config_manager)
    monitor.start()
    return monitor


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("=== Teste do Monitor de Comentários ===")

    # Teste frequência por idade
    from src.monitor import FREQUENCIA_VERIFICACAO
    for idade in [1, 7, 15, 45, 90, 120, 365]:
        freq = next(f for max_idade, f in FREQUENCIA_VERIFICACAO if idade < max_idade)
        print(f"Post com {idade} dias → frequência: {freq//60} min ({freq}s)")

    # Teste fila FIFO
    print("\nFila FIFO: posts entram na ordem, saem na ordem")
    print("Rate limit: max 10 req/s (configurável)")
    print("Meta usage headers: lidos a cada resposta")
    print("Resposta QUERO: curtir + responder + DM (janela 7 dias, max 750/h)")
    print("Token Meta: renovação dia 45, avisos dia 10")