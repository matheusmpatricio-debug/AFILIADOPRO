"""core/dispatcher.py - publicacao automatica da fila de posts agendados.

Dois modos de entrada:
  * `publicar_fila(post_ids=None, intervalo_seg=600, dry_run=None)`:
    publica uma lista de posts (ou todos com status='agendado', ordenados por
    scheduled_at/id). Espera `intervalo_seg` ENTRE posts, nao apos o ultimo.
  * `run_due(dry_run=None)`: publica apenas os posts vencidos
    (scheduled_at <= now) - e o modo que um cron deve chamar.

Regras:
  * Idempotente: quem ja tem external_post_id ou status 'publicado'/'encerrado'
    nao e republicado.
  * Respeita DRY_RUN (de SETTINGS["defaults"]["dry_run"] se nao informado); no
    DRY_RUN o publisher do canal devolve status 'agendado' e nada sai.
  * Registra external_post_id, published_at, status ('publicado'/'erro') e
    error_message no banco.
  * Nao publica canais desabilitados em settings.yaml.
  * Nunca propaga excecao do publisher: erro vira status 'erro' + log.

CLI:
    python -m core.dispatcher --now --intervalo 600 [--ids id1,id2,...]
    python -m core.dispatcher --due [--ids id1,id2,...] [--limite N]
"""
import argparse
import sys
import time
from datetime import datetime, timedelta

from config import SETTINGS
from core.database_manager import DatabaseManager

#publishers sao importados dentro da funcao para nao carregar dependencias de
# rede na importacao do modulo (CLI --help continua leve).

STATUS_PUBLICADO = "publicado"
STATUS_AGENDADO = "agendado"
STATUS_ERRO = "erro"
STATUS_ENCERRADO = "encerrado"

# status que ja encerram o post: nao ha o que republicar
_STATUS_FINAL = (STATUS_PUBLICADO, STATUS_ENCERRADO)

# Idempotencia: sai da fila quem ja tem external_post_id ou status final.
# Post com status 'erro' permanece elegivel (pode ser retentado).
_SQL_NAO_REPUBLICAVEL = (
    "(p.status NOT IN ('publicado','encerrado') AND p.external_post_id IS NULL)"
)

# Canais que o dispatcher sabe publicar. O que esta em settings.yaml mas nao
# aqui (ex.: whatsapp) e tratado como "desabilitado" - settings manda.
_CANAIS = tuple(SETTINGS["channels"].keys())


def _publisher(canal):
    """Importa o publisher do canal sob demanda (evita import de rede no modulo)."""
    if canal == "telegram":
        from skills import telegram_publisher as pub
    else:
        from skills import instagram_publisher as pub
    return pub


class Dispatcher:
    """Publica posts da tabela `posts` respeitando o publisher de cada canal."""

    # Limites maximos de publicacoes por canal, diariamente (feed + stories).
    # Definidos em settings: defaults.max_posts_per_day (IG) e
    # channels.telegram.max_products_per_day (Telegram).
    #
    # Para testes de unidade que nao querem usar o settings real, estes podem
    # ser sobrados via atributos de instancia.
    IG_LIMIT = 20
    TELEGRAM_LIMIT = 12

    def __init__(self, db=None, dry_run=None, sleep_fn=None):
        self.db = db or DatabaseManager()
        # DRY_RUN explicito vence; senao usa settings.yaml (dry_run padrao true)
        if dry_run is None:
            dry_run = SETTINGS["defaults"]["dry_run"]
        self.dry_run = bool(dry_run)
        # injecao de relogio: testes contam os intervalos sem dormir de verdade
        self.sleep = sleep_fn or time.sleep
        # sobrescreve os limites padroes se o settings der valores diferentes
        self.ig_limit = self.IG_LIMIT
        self.telegram_limit = self.TELEGRAM_LIMIT
        self._limites = {
            "instagram": self._ig_limit("instagram"),
            "instagram_story": self._ig_limit("instagram_story"),
            "telegram": self._telegram_limit(),
        }

    # ---------- leitura ----------
    def _ig_limit(self, canal="instagram"):
        """Limite diario por canal: 6 feed e 10 stories (settings.yaml)."""
        ig = SETTINGS.get("channels", {}).get("instagram", {})
        defaults = SETTINGS.get("defaults", {})
        if canal == "instagram_story":
            return int(ig.get("max_stories_per_day", 10))
        return int(ig.get("max_posts_per_day",
                          defaults.get("max_posts_per_day", self.IG_LIMIT)))

    def _telegram_limit(self):
        """Limite diario de produtos no Telegram."""
        return int(
            SETTINGS.get("channels", {})
            .get("telegram", {})
            .get("max_products_per_day", self.TELEGRAM_LIMIT)
        )

    def _contar_publicados_hoje(self, canal):
        """Retorna quantos posts ja foram publicados no canal hoje."""
        now = datetime.now()
        hoje = now.strftime("%Y-%m-%d")
        amanha = (now + timedelta(days=1)).strftime("%Y-%m-%d")
        where = (
            "channel = ? AND status = 'publicado' AND "
            "REPLACE(COALESCE(published_at, scheduled_at), 'T', ' ') >= ? "
            "AND REPLACE(COALESCE(published_at, scheduled_at), 'T', ' ') < ?"
        )
        params = (canal, hoje, amanha)
        cur = self.db.conn.execute(
            f"SELECT COUNT(*) AS n FROM posts WHERE {where}", params
        )
        return cur.fetchone()["n"]

    def _tem_capacidade(self, canal):
        """Verifica se o canal ainda pode publicar hoje, respeitando o limite."""
        limite = self._limites.get(canal)
        if limite is None:
            return True  # canal nao tem limite configurado
        atual = self._contar_publicados_hoje(canal)
        return atual < limite

    # ---------- leitura ----------
    def listar_fila(self, post_ids=None):
        """Fila de trabalho: status='agendado', ordenada por scheduled_at/id.

        Com `post_ids`, limita a esses ids (na ordem em que foram pedidos).
        """
        if post_ids:
            where_ids = ",".join("?" for _ in post_ids)
            sql = (
                f"SELECT p.* FROM posts p WHERE p.id IN ({where_ids}) "
                f"AND {_SQL_NAO_REPUBLICAVEL} "
                f"ORDER BY p.scheduled_at IS NULL, p.scheduled_at, p.id"
            )
            params = tuple(int(i) for i in post_ids)
        else:
            sql = (
                "SELECT p.* FROM posts p WHERE "
                f"{_SQL_NAO_REPUBLICAVEL} "
                "ORDER BY p.scheduled_at IS NULL, p.scheduled_at, p.id"
            )
            params = ()
        cur = self.db.conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def listar_vencidos(self, post_ids=None, limite=None, now=None):
        """Apenas posts com scheduled_at <= now (agendamento automatico)."""
        now = now or datetime.now()
        now_iso = _iso(now)
        rows = []
        if post_ids:
            where_ids = ",".join("?" for _ in post_ids)
            sql = (
                f"SELECT p.* FROM posts p WHERE p.id IN ({where_ids}) AND "
                f"{_SQL_NAO_REPUBLICAVEL} AND p.scheduled_at IS NOT NULL "
                f"AND p.scheduled_at<=? ORDER BY p.scheduled_at, p.id"
            )
            params = tuple(int(i) for i in post_ids) + (now_iso,)
        else:
            sql = (
                f"SELECT p.* FROM posts p WHERE {_SQL_NAO_REPUBLICAVEL} "
                "AND p.scheduled_at IS NOT NULL AND p.scheduled_at<=? "
                "ORDER BY p.scheduled_at, p.id"
            )
            params = (now_iso,)
        if limite:
            sql += " LIMIT ?"
            params = params + (int(limite),)
        cur = self.db.conn.execute(sql, params)
        rows = [dict(r) for r in cur.fetchall()]
        return rows

    def carregar_produto(self, product_id):
        row = self.db.conn.execute(
            "SELECT * FROM products WHERE id=?", (product_id,)
        ).fetchone()
        return dict(row) if row else {}

    # ---------- publicacao ----------
    def publicar_um(self, post):
        """Publica UM post pelo publisher do canal. Retorna o registro atualizado.

        Nao lança exceção: qualquer falha vira status 'erro' persistido.
        """
        pid = post["id"]
        canal = post.get("channel")
        produto = self.carregar_produto(post.get("product_id"))
        caption = post.get("caption") or ""
        slot = self._slot_de(post)

        if canal not in _CANAIS or not SETTINGS["channels"].get(canal, {}).get("enabled", False):
            return self._persistir_erro(pid, f"canal desabilitado: {canal}")

        media_path = post.get("media_path")
        if canal == "telegram" and not media_path:
            # telegram_publisher.publish monta `photo=@<path>`; sem midia o curl
            # falha com erro opaco. Falamos antes, com mensagem clara.
            return self._persistir_erro(
                pid, "media_path ausente: Telegram exige arte (photo)")

        if self.dry_run:
            # DRY_RUN decidido pelo dispatcher: nem chama o publisher, para ter
            # a certeza de que nada sai. Mantem 'agendado' e nao grava external
            # id, permitindo publicar de verdade depois.
            self.db.log("INFO", "Dispatcher",
                        f"[DRY_RUN] {canal} post {pid}: nao publicou")
            return {"id": pid, "status": STATUS_AGENDADO, "external_post_id": None,
                    "published_at": None, "error_message": None, "canal": canal}

        # Verifica o limite diario do canal (feed + stories juntos para IG)
        if not self._tem_capacidade(canal):
            msg = (f"limite diario atingido: {canal} ja atingiu o maximo de "
                   f"publicacoes hoje")
            self.db.log("WARNING", "Dispatcher",
                        f"post {pid}: {msg}")
            return self._persistir_erro(pid, msg)

        try:
            pub = _publisher(canal)
            funcao = pub.publish_story if canal == "instagram_story" else pub.publish
            res = funcao(produto, caption, media_path, slot)
        except Exception as e:  # publisher nao deve derrubar a fila
            return self._persistir_erro(pid, str(e))

        if not isinstance(res, dict):
            return self._persistir_erro(pid, "publisher retornou tipo inesperado")

        if res.get("status") == STATUS_PUBLICADO:
            ext = (res.get("external_post_id")
                   or res.get("message_id")
                   or res.get("id"))
            self.db.conn.execute(
                "UPDATE posts SET status=?, external_post_id=?, published_at=?, "
                "error_message=NULL WHERE id=?",
                (STATUS_PUBLICADO, str(ext) if ext is not None else None,
                 datetime.now().isoformat(), pid),
            )
            self.db.conn.commit()
            self.db.log("INFO", "Dispatcher",
                        f"{canal} post {pid} publicado (external {ext})")
            return {"id": pid, "status": STATUS_PUBLICADO, "external_post_id": ext,
                    "published_at": datetime.now().isoformat(), "canal": canal}

        msg = res.get("error_message") or res.get("raw") or res.get("note") \
            or "publisher nao confirmou publicacao"
        return self._persistir_erro(pid, str(msg))

    def publicar_fila(self, post_ids=None, intervalo_seg=600):
        """Publica a fila (ou os ids pedidos), esperando entre posts.

        O intervalo e aplicado APENAS entre publicacoes (nunca apos a ultima).
        """
        fila = self.listar_fila(post_ids)
        resultados = []
        for i, post in enumerate(fila):
            if i and intervalo_seg:
                self.sleep(intervalo_seg)
            resultados.append(self.publicar_um(post))
        return resultados

    def run_due(self, post_ids=None, limite=None):
        """Publica somente os posts vencidos (scheduled_at <= now).

        Sem intervalo proprio: aqui o ritmo quem dita e o cron (que roda de
        tempos em tempos), nao a fila.
        """
        vencidos = self.listar_vencidos(post_ids, limite=limite)
        return [self.publicar_um(post) for post in vencidos]

    # ---------- internos ----------
    def _persistir_erro(self, pid, mensagem):
        self.db.conn.execute(
            "UPDATE posts SET status=?, error_message=? WHERE id=?",
            (STATUS_ERRO, mensagem, pid),
        )
        self.db.conn.commit()
        self.db.log("ERROR", "Dispatcher", f"post {pid}: {mensagem}")
        return {"id": pid, "status": STATUS_ERRO, "external_post_id": None,
                "published_at": None, "error_message": mensagem}

    @staticmethod
    def _slot_de(post):
        """Slot de publicacao (usado apenas para mensagens/links do publisher)."""
        canal = post.get("channel") or "telegram"
        agendado = post.get("scheduled_at")
        hora = None
        if agendado:
            try:
                hora = datetime.fromisoformat(str(agendado)).hour
            except ValueError:
                hora = None
        if hora is None:
            hora = datetime.now().hour
        return {"channel": canal, "weekday": datetime.now().weekday(),
                "hour": float(hora)}


def _iso(dt):
    """Normaliza datas nos dois formatos presentes no banco ('T' ou espaco)."""
    s = dt.isoformat() if hasattr(dt, "isoformat") else str(dt)
    return s.replace(" ", "T")


# ---------- API funcional (assinaturas do briefing) ----------
def publicar_fila(post_ids=None, intervalo_seg=600, dry_run=None):
    """Publica a fila. Veja Dispatcher.publicar_fila."""
    d = Dispatcher(dry_run=dry_run)
    try:
        return d.publicar_fila(post_ids=post_ids, intervalo_seg=intervalo_seg)
    finally:
        d.db.close()


def run_due(dry_run=None, post_ids=None, limite=None):
    """Publica os posts vencidos. Veja Dispatcher.run_due."""
    d = Dispatcher(dry_run=dry_run)
    try:
        return d.run_due(post_ids=post_ids, limite=limite)
    finally:
        d.db.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Dispatcher de publicacoes do AfiliadoPro")
    ap.add_argument("--now", action="store_true",
                    help="publica a fila imediatamente (todos os agendados)")
    ap.add_argument("--due", action="store_true",
                    help="publica apenas posts vencidos (para cron periodico)")
    ap.add_argument("--ids", default=None,
                    help="lista separada por virgula de ids de posts")
    ap.add_argument("--intervalo", type=float, default=600,
                    help="segundos entre posts no --now (padrao 600)")
    ap.add_argument("--limite", type=int, default=None,
                    help="maximo de posts no --due")
    ap.add_argument("--dry-run", dest="dry_run", action="store_true",
                    default=None, help="forca DRY_RUN (nao publica nada)")
    args = ap.parse_args(argv)

    if not args.now and not args.due:
        ap.error("informe --now ou --due")

    post_ids = None
    if args.ids:
        try:
            post_ids = [int(x.strip()) for x in args.ids.split(",") if x.strip()]
        except ValueError:
            ap.error("--ids deve ser uma lista de inteiros separados por virgula")

    d = Dispatcher(dry_run=args.dry_run)
    try:
        if args.due:
            res = d.run_due(post_ids=post_ids, limite=args.limite)
        else:
            res = d.publicar_fila(post_ids=post_ids, intervalo_seg=args.intervalo)
    finally:
        d.db.close()

    por_status = {}
    for r in res:
        por_status[r["status"]] = por_status.get(r["status"], 0) + 1
    print("dispatch:", "nenhum post" if not res else
          ", ".join(f"{v} {k}" for k, v in sorted(por_status.items())))
    for r in res:
        print(f"  post {r['id']} [{r.get('canal', '?')}] -> {r['status']}"
              + (f" ({r['error_message']})" if r.get("error_message") else ""))
    # erro em qualquer post derruba o exit code (util para o cron avisar)
    return 1 if any(r["status"] == STATUS_ERRO for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
