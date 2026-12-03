"""skills/marketing_analysis.py - TÓPICO: pesquisar referências e tendências.

Fonte de busca: DuckDuckGo Lite (HTML) via `requests` (dependência declarada
em requirements.txt). Nao usa `hermes_tools` e nao simula resultados: quando
a busca falha, o retorno traz status 'indisponivel' com o erro explicito.

PASSO 1:
Analisar perfis da mesma area de promocoes:
  - procurar perfis que ja tem bom desempenho (segredos de engajamento,
    hashtags, frequency, tipo de conteudo);
  - procurar referenciais, produtos que podem performar bem;
  - buscar tendencias, tags e toda informacao que ajude o perfil crescer;
  - guardar tudo para usar de inspiracao.

PASSO 2:
Esta funcao e pronta para ser usada pelo agente de IA. Ela nao decide
sozinha - apenas entrega dados em um formato que o agente decide o que
fazer.

Exemplo de uso:
  >>> from skills.marketing_analysis import search_trends, save_inspiration
  >>> res = search_trends(["churros feminino"])
  >>> res["status"]
  'ok'
  >>> save_inspiration("churros feminino", res)
"""
import json
import os
import time
from html.parser import HTMLParser

import requests

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DB_PATH = os.path.join(BASE_DIR, "database", "afiliadopro.db")

SEARCH_URL = "https://lite.duckduckgo.com/lite/"
SEARCH_TIMEOUT = 15
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120 Safari/537.36")
MAX_RESULTS = 5


class _DDGParser(HTMLParser):
    """Extrai titulo/link/snippet dos resultados do DuckDuckGo Lite."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.snippets = []
        self._href = None
        self._buf = None
        self._in_snippet = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and "result-link" in (a.get("class") or ""):
            self._href = a.get("href")
            self._buf = []
        elif tag == "td" and "result-snippet" in (a.get("class") or ""):
            self._in_snippet = True
            self._buf = []

    def handle_data(self, data):
        if self._buf is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href:
            self.links.append({"titulo": "".join(self._buf or []).strip(),
                               "link": _resolve_url(self._href)})
            self._href = None
            self._buf = None
        elif tag == "td" and self._in_snippet:
            self.snippets.append("".join(self._buf or []).strip())
            self._in_snippet = False
            self._buf = None


def _resolve_url(href):
    """Converte o redirect do DuckDuckGo (`...?uddg=...`) na URL final."""
    if not href:
        return ""
    if href.startswith("//"):
        href = "https:" + href
    if "uddg=" in href:
        from urllib.parse import parse_qs, unquote, urlparse
        qs = parse_qs(urlparse(href).query)
        if qs.get("uddg"):
            return unquote(qs["uddg"][0])
    return href


def _buscar(termo, categoria, limite=MAX_RESULTS):
    """Uma consulta ao DuckDuckGo Lite. Falhas chegam como excecao (nunca silentes)."""
    resp = requests.get(SEARCH_URL, params={"q": termo},
                        headers={"User-Agent": USER_AGENT}, timeout=SEARCH_TIMEOUT)
    if resp.status_code != 200:
        raise RuntimeError("HTTP %s" % resp.status_code)
    parser = _DDGParser()
    parser.feed(resp.text)
    itens = []
    for i, link in enumerate(parser.links[:limite]):
        itens.append({
            "categoria": categoria,
            "termo_busca": termo,
            "titulo": link["titulo"],
            "link": link["link"],
            "descricao": parser.snippets[i] if i < len(parser.snippets) else "",
        })
    return itens


def _conn(db_path=None):
    import sqlite3
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def save_inspiration(categoria, dados, db_path=None):
    """Salva a pesquisa de inspiracao no banco (log INFO)."""
    try:
        os.makedirs(os.path.dirname(db_path or DB_PATH), exist_ok=True)
        conn = _conn(db_path)
        try:
            conn.execute(
                "INSERT INTO logs (level, module, message, created_at)"
                " VALUES (?, ?, ?, ?)",
                ("INFO", "marketing_analysis",
                 f"[{categoria}] {json.dumps(dados, ensure_ascii=False)}",
                 time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            conn.commit()
        finally:
            conn.close()
        print(f"[Marketing] Inspiracao salva: {categoria}")
    except Exception as e:
        print(f"[Marketing] Falha ao salvar: {e}")


def search_trends(categorias, limite=MAX_RESULTS):
    """Pesquisa tendencias e referenciais no DuckDuckGo Lite.

    Retorna dict:
      {"status": "ok" | "indisponivel", "resultados": [...], "erro": str|None}

    Nunca simula resultados: se a busca falhar, status='indisponivel' e o
    erro vem preenchido.
    """
    if isinstance(categorias, str):
        categorias = [categorias]
    resultados, erros = [], []
    for cat in categorias or []:
        for termo in (f"{cat} promocao", f"melhor {cat} 2026", f"novidades {cat}"):
            try:
                resultados.extend(_buscar(termo, cat))
            except Exception as exc:
                erros.append(f"{termo}: {exc}")
    # dedupe por link, mantendo a ordem
    vistos, unicos = set(), []
    for r in resultados:
        chave = r.get("link") or r.get("titulo")
        if not chave or chave in vistos:
            continue
        vistos.add(chave)
        unicos.append(r)
    unicos = unicos[:limite]
    if not unicos:
        return {"status": "indisponivel", "resultados": [],
                "erro": "; ".join(erros) or "busca sem resultados"}
    return {"status": "ok", "resultados": unicos, "erro": None}


if __name__ == "__main__":
    print(search_trends(["alimentado", "decor", "eletronico"], limite=5))
