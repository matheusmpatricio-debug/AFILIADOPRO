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
import os
import subprocess
import time
import urllib.parse
import urllib.request

API = "https://graph.facebook.com/v27.0"
MAX_TENTATIVAS_STATUS = 30
INTERVALO_STATUS = 2


def _token():
    return os.getenv("META_ACCESS_TOKEN", "")


def _ig():
    return os.getenv("INSTAGRAM_BUSINESS_ID", "")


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


if __name__ == "__main__":
    from core.constants import MOCK_PRODUCTS
    p = MOCK_PRODUCTS[0]
    print(publish_feed(p, "Teste", "assets/arts/demo_feed.png", {}))
