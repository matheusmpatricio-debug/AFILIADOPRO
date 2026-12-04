"""skills/instagram_publisher.py - publica no Feed/Stories via Meta Graph API.

Fluxo oficial (container-based):
  1) POST /{ig-id}/media        -> cria container (image_url publica + caption)
  2) GET  /{container}?fields=status_code -> aguarda FINISHED (com retry/timeout)
  3) POST /{ig-id}/media_publish -> publica (creation_id)

A API do Instagram exige imagem por URL publica. O catbox.moe so e usado se
responder OK; caso contrario o publish falha com erro claro (nao publica com
URL local/quebrada).
"""
import json
import logging
import os
import subprocess
import time
import urllib.parse
import urllib.request

logger = logging.getLogger(__name__)

API = "https://graph.facebook.com/v27.0"
MAX_TENTATIVAS_STATUS = 30
INTERVALO_STATUS = 2


def _get_settings_from_db():
        """Busca configurações do banco de dados (fallback quando não estão no .env)."""
    try:
        import sqlite3
        import os as os_path
        db_path = os_path.join(os_path.dirname(os_path.dirname(os_path.abspath(__file__))),
                               "database", "afiliadopro.db")
        if os_path.exists(db_path):
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT key, value FROM settings")
            settings = {}
            for row in cursor.fetchall():
                settings[row['key']] = row['value']
            conn.close()
            return settings
    except Exception:
        pass
    return {}


def _token():
    """Retorna o token de acesso da Meta, priorizando o banco de dados."""
    token = os.getenv("META_ACCESS_TOKEN", "")
    if not token:
        settings = _get_settings_from_db()
        token = settings.get("META_ACCESS_TOKEN", settings.get("INSTAGRAM_ACCESS_TOKEN", ""))
    return token


def _ig():
    """Retorna o Instagram Business ID, priorizando o banco de dados."""
    ig_id = os.getenv("INSTAGRAM_BUSINESS_ID", "")
    if not ig_id:
        settings = _get_settings_from_db()
        ig_id = settings.get("INSTAGRAM_BUSINESS_ID", "")
    return ig_id


def _request(path, params, method="POST"):
    params = dict(params)
    params["access_token"] = _token()
    url = f"{API}{path}"
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url)
    else:
        req = urllib.request.Request(
            url, data=urllib.parse.urlencode(params).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def upload_image(path):
    """Hospeda a imagem local e devolve a URL publica (catbox.moe).

    Retorna None se o servico falhar (a API do Instagram precisa de URL valida).
    """
    try:
        out = subprocess.run(
            ["curl", "-s", "-F", "reqtype=fileupload", "-F", f"fileToUpload=@{path}",
             "https://catbox.moe/user/api.php"],
            capture_output=True, timeout=120, check=False)
        url = out.stdout.decode("utf-8", errors="replace").strip()
        if url.startswith("http"):
            return url
    except Exception:
        pass
    return None


def _public_url(image):
    if not image:
        return None
    if image.startswith("http://") or image.startswith("https://"):
        return image
    if os.path.exists(image):
        return upload_image(image)
    return None


def _aguardar_finished(container_id, tentativas=MAX_TENTATIVAS_STATUS,
                       intervalo=INTERVALO_STATUS):
    """Poll do status do container. Retorna True se FINISHED/PUBLISHED.

    Erro de leitura e tratado como 'ainda nao pronto' e o loop continua; ao fim
    das tentativas devolve False (o publish nao e feito sem FINISHED).
    """
    for _ in range(tentativas):
        try:
            st = _request(f"/{container_id}", {"fields": "status_code"}, method="GET")
        except Exception:
            time.sleep(intervalo)
            continue
        if st.get("status_code") in ("FINISHED", "PUBLISHED"):
            return True
        time.sleep(intervalo)
    return False


def _alt_text(product, alt_text=None):
    """Alt text da imagem: usa o passado ou deriva do produto (copywriter)."""
    if alt_text:
        return alt_text
    from skills.copywriter import alt_text as gerar_alt_text
    try:
        return gerar_alt_text(product)
    except Exception:
        titulo = (product or {}).get("title") or "Produto"
        return f"Foto de {titulo}."


def publish_feed(product, caption, image, slot=None, alt_text=None):
    """Feed (imagem): container + publish.

    Graph v27 aceita `alt_text` no POST /{ig-id}/media para posts de imagem.
    Reels e Stories nao sao compativeis com o campo (ver publish_story).
    """
    ig = _ig()
    if not ig:
        return {"status": "erro", "error_message": "INSTAGRAM_BUSINESS_ID ausente"}
    url = _public_url(image)
    if not url:
        return {"status": "erro", "error_message": "image_url publica ausente"}
    params = {"image_url": url, "caption": caption}
    alt = _alt_text(product, alt_text)
    if alt:
        params["alt_text"] = alt
    try:
        container = _request(f"/{ig}/media", params)
    except Exception as e:
        return {"status": "erro", "error_message": str(e)}
    cid = container.get("id")
    if not cid:
        return {"status": "erro", "raw": container}
    if not _aguardar_finished(cid):
        return {"status": "erro", "error_message": "container nao chegou a FINISHED",
                "container": cid}
    try:
        pub = _request(f"/{ig}/media_publish", {"creation_id": cid})
    except Exception as e:
        return {"status": "erro", "error_message": str(e), "container": cid}
    return {"status": "publicado", "id": pub.get("id"), "container": cid, "url": url}


# apelido usado pelo engine
publish = publish_feed


def publish_story(product, caption, image, slot=None):
    """Story: mesmo fluxo, com media_type=STORIES.

    Limitacao da Graph v27: o campo `alt_text` (texto alternativo) so vale para
    posts de imagem no feed; **Stories e Reels nao aceitam**. Por isso o story
    e o reel ficam sem alt text (documentado em MODO_DE_USO.md).
    """
    ig = _ig()
    if not ig:
        return {"status": "erro", "error_message": "INSTAGRAM_BUSINESS_ID ausente"}
    url = _public_url(image)
    if not url:
        return {"status": "erro", "error_message": "image_url publica ausente"}
    try:
        container = _request(f"/{ig}/media", {
            "image_url": url, "caption": caption, "media_type": "STORIES"})
    except Exception as e:
        return {"status": "erro", "error_message": str(e)}
    cid = container.get("id")
    if not cid:
        return {"status": "erro", "raw": container}
    if not _aguardar_finished(cid):
        return {"status": "erro", "error_message": "container nao chegou a FINISHED",
                "container": cid}
    try:
        pub = _request(f"/{ig}/media_publish", {"creation_id": cid})
    except Exception as e:
        return {"status": "erro", "error_message": str(e), "container": cid}
    return {"status": "publicado", "id": pub.get("id"), "container": cid, "url": url}


def publish_reel(product, caption, video_url, slot=None):
    """Reel (vídeo curto): usa o endpoint de upload de vídeo.

    O Instagram Graph API exige que o vídeo já esteja hospedado em uma URL pública.
    O fluxo é similar ao feed/stories, mas com upload de vídeo.
    """
    ig = _ig()
    if not ig:
        return {"status": "erro", "error_message": "INSTAGRAM_BUSINESS_ID ausente"}

    # Para Reels, precisamos usar o endpoint correto
    # POST /{ig-user-id}/media com video_url e media_type=REELS
    url = video_url if video_url.startswith("http") else _public_url(video_url)
    if not url:
        return {"status": "erro", "error_message": "video_url publica ausente"}

    # Verificar se o vídeo é acessível (necessário para o Instagram)
    import requests
    try:
        resp = requests.head(url, timeout=10)
        if resp.status_code != 200:
            return {"status": "erro", "error_message": f"video_url inacessivel (HTTP {resp.status_code})"}
        video_type = resp.headers.get('content-type', '')
        if not any(t in video_type for t in ['video', 'mp4', 'mpeg', 'quicktime']):
            logger.warning(f"URL pode nao ser video: {video_type}")
    except Exception as e:
        return {"status": "erro", "error_message": f"erro ao verificar video: {str(e)}"}

    try:
        # Criar o container do Reel com media_type=REELS
        container = _request(f"/{ig}/media", {
            "video_url": url,
            "caption": caption,
            "media_type": "REELS"
        })
    except Exception as e:
        return {"status": "erro", "error_message": str(e)}

    cid = container.get("id")
    if not cid:
        return {"status": "erro", "raw": container}

    if not _aguardar_finished(cid):
        return {"status": "erro", "error_message": "container nao chegou a FINISHED",
                "container": cid}

    try:
        pub = _request(f"/{ig}/media_publish", {"creation_id": cid})
    except Exception as e:
        return {"status": "erro", "error_message": str(e), "container": cid}

    return {"status": "publicado", "id": pub.get("id"), "container": cid, "url": url}


# Alias para reels (publish_story usa media_type=STORIES, publish_reel usa REELS)
publish = publish_feed


if __name__ == "__main__":
    from core.constants import MOCK_PRODUCTS
    p = MOCK_PRODUCTS[0]
    print(publish_feed(p, "Teste", "assets/arts/demo_feed.png", {}))
