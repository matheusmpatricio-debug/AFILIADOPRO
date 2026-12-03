"""skills/instagram_interactions.py - curtir, responder comentarios e DM.

- like_comment(comment_id)  -> POST /{ig-id}/likes?comment_id=
- reply_comment(comment_id)  -> POST /{comment-id}/replies
- private_reply(comment_id) -> POST /{page-id}/messages {recipient:{comment_id}}
- get_comments(media_id)    -> GET  /{media-id}/comments
- delete_media(media_id)    -> DELETE /{media-id} (remover post)
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

API = "https://graph.facebook.com/v27.0"


def _user_token():
    return os.getenv("META_ACCESS_TOKEN", "")


def _ig():
    return os.getenv("INSTAGRAM_BUSINESS_ID", "")


def _page_id():
    return os.getenv("FACEBOOK_PAGE_ID", "")


def page_token(user_token=None):
    """O Page access token (necessario para /messages)."""
    token = user_token or _user_token()
    if not token or not _page_id():
        return None
    url = f"{API}/me/accounts?fields=id,access_token&access_token={urllib.parse.quote(token)}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            data = json.loads(r.read().decode())
    except Exception as e:
        print("[IG] erro ao obter page token:", e)
        return None
    for p in data.get("data", []):
        if str(p.get("id")) == _page_id():
            return p.get("access_token")
    return None


def _req(path, params=None, method="GET", body=None, token=None):
    params = dict(params or {})
    params["access_token"] = token or _user_token()
    url = f"{API}{path}"
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url)
    else:
        url += "?" + urllib.parse.urlencode(params)
        if body is not None:
            req = urllib.request.Request(
                url, data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"})
        else:
            req = urllib.request.Request(url, data=urllib.parse.urlencode(params).encode())
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def _erro_body(exc):
    """Le o body de um HTTPError (quando disponivel) sem expor token."""
    if hasattr(exc, "read"):
        try:
            return exc.read().decode("utf-8", "ignore")
        except Exception:
            return ""
    return ""


def is_rate_limit_error(exc):
    """Verdadeiro se a excecao indica rate limit do Graph API.

    O monitor usa isso para pausar BACKOFF_SECS (5 min) em vez de varrer
    em cima do limite.
    """
    corpo = _erro_body(exc)
    low = (corpo + " " + str(exc)).lower()
    if "rate limit" in low or "limit reached" in low or "too many calls" in low:
        return True
    for sub in ("#17", "#4", "#32", "#613", "#80000", "#80004", "#80008"):
        if sub in corpo:
            return True
    return False


def like_comment(comment_id):
    """Curte um comentario. O comment_id vai so na query (nao no body)."""
    try:
        url = (f"{API}/{_ig()}/likes?comment_id={urllib.parse.quote(str(comment_id))}"
               f"&access_token={urllib.parse.quote(_user_token())}")
        req = urllib.request.Request(
            url, data=b"", method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return bool(json.loads(r.read().decode()).get("success"))
    except Exception as e:
        print("[IG] erro ao curtir:", e)
        return False


def reply_comment(comment_id, message):
    try:
        r = _req(f"/{comment_id}/replies", {"message": message}, "POST")
        return r.get("id")
    except Exception as e:
        print("[IG] erro ao responder:", e)
        return None


def private_reply(comment_id, message):
    """DM vinculada ao comentario (1 por comentario). Retenta em falha transiente.

    Retorna o message_id, ou "already_replied" se a DM ja foi enviada antes.
    """
    pt = page_token()
    if not pt:
        print("[IG] sem page token; DM nao enviada")
        return None
    import time as _t
    for attempt in range(4):
        try:
            r = _req(f"/{_page_id()}/messages", None, "POST",
                     body={"recipient": {"comment_id": comment_id},
                           "message": {"text": message}}, token=pt)
            return r.get("message_id")
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:300]
            print(f"[IG] private reply tentativa {attempt+1}: HTTP {e.code} {body}")
            if e.code == 400:
                # DM ja enviada anteriormente -> trata como ok
                # (subcode 2534023 = "o comentario ja tem uma resposta")
                if "2534023" in body or "already has a reply" in body:
                    return "already_replied"
                # comentario antigo nao aceita DM nunca (subcode 2534024)
                if "2534024" in body:
                    return "too_old"
                # erro de regra -> nao retenta
                return None
            _t.sleep(3)
        except Exception as e:
            print(f"[IG] private reply tentativa {attempt+1}: {e}")
            _t.sleep(3)
    return None


def get_comments(media_id):
    """Lista comentarios da midia.

    Usa /ordered_comments (ordem de exibicao, nao perde comentario em posts
    novos) com fallback para /comments. Se os dois falharem por rate limit,
    relanca a excecao para o monitor aplicar backoff.
    """
    ultima = None
    for endpoint in ("ordered_comments", "comments"):
        try:
            r = _req(f"/{media_id}/{endpoint}",
                     {"fields": "id,text,username,timestamp"})
            data = r.get("data", [])
            if data:
                return data
            ultima = None
        except Exception as e:
            print(f"[IG] erro ao ler {endpoint} de {media_id}:", e)
            ultima = e
    if ultima is not None and is_rate_limit_error(ultima):
        raise ultima
    return []


def get_comment(comment_id):
    """Retorna o comentario com as replies (para saber se o bot ja respondeu)."""
    try:
        r = _req(f"/{comment_id}",
                 {"fields": "id,text,username,replies{id,text,username}"})
        return r
    except Exception as e:
        print(f"[IG] erro ao ler comentario {comment_id}:", e)
        return {}


_IG_USERNAME = {"value": None}


def ig_username():
    """Username da conta IG (cache)."""
    if _IG_USERNAME["value"]:
        return _IG_USERNAME["value"]
    try:
        r = _req(f"/{_ig()}", {"fields": "username"})
        _IG_USERNAME["value"] = r.get("username") or ""
    except Exception:
        _IG_USERNAME["value"] = ""
    return _IG_USERNAME["value"]


def delete_media(media_id):
    """Remove um post do feed (nao ha 'arquivar' pela API; ha deletar)."""
    try:
        r = _req(f"/{media_id}", None, "DELETE")
        return r.get("success", False)
    except Exception as e:
        print("[IG] erro ao deletar media:", e)
        return False
