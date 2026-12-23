"""
Geração de Relatórios - Etapa 6.

Relatórios conforme CLAUDE.md:
- Publicações: o que foi postado, onde, quando, a que preço
- Engajamento: média de comentários por post, produtos com mais engajamento
- Filas: tamanho, ritmo, tempo estimado para esvaziar, verificacoes/dia

Retenção: posts e comentários guardados por 5 anos (não apagar histórico).
"""

import logging
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any

from src.database import get_connection
from src.config import load_config

logger = logging.getLogger(__name__)


def gerar_relatorio_publicacoes(conn) -> List[Dict[str, Any]]:
    """
    Relatório de publicações: o que foi postado, onde, quando, a que preço.

    Usa a tabela publications + products.
    """
    cursor = conn.execute("""
        SELECT pub.id, pub.channel, pub.status, pub.external_id,
               pub.price_at_publication, pub.published_at,
               p.title, p.store, p.current_price
        FROM publications pub
        JOIN products p ON pub.product_id = p.id
        ORDER BY pub.published_at ASC
    """)
    relatorio = []
    for row in cursor.fetchall():
        relatorio.append({
            "id": row["id"],
            "produto": row["title"],
            "loja": row["store"],
            "canal": row["channel"],
            "status": row["status"],
            "external_id": row["external_id"],
            "preco": row["price_at_publication"],
            "publicado_em": row["published_at"],
        })
    return relatorio


def gerar_relatorio_engajamento(conn) -> Dict[str, Any]:
    """
    Engajamento: média de comentários por post, produtos com mais engajamento.

    Regra de retenção: posts e comentários guardados por 5 anos (não apagar).
    """
    # Média de comentários por post (dos últimos N posts publicados)
    cursor = conn.execute("""
        SELECT COUNT(*) as total_comentarios,
               COUNT(DISTINCT post_id) as total_posts
        FROM comments
        WHERE replied_publicly = 1 OR dm_sent = 1 OR keyword_matched = 1
    """)
    row = cursor.fetchone()
    total_comentarios = row["total_comentarios"] if row else 0
    total_posts = row["total_posts"] if row else 0

    media = total_comentarios / total_posts if total_posts > 0 else 0

    # Produtos com mais engajamento (comentários)
    cursor = conn.execute("""
        SELECT p.title, COUNT(c.id) as num_comentarios
        FROM products p
        LEFT JOIN comments c ON c.post_id IN (SELECT id FROM posts WHERE product_id = p.id)
        GROUP BY p.id
        ORDER BY num_comentarios DESC
        LIMIT 10
    """)

    produtos_top = []
    for row in cursor.fetchall():
        produtos_top.append({
            "titulo": row["title"],
            "num_comentarios": row["num_comentarios"],
        })

    return {
        "media_comentarios_por_post": round(media, 2),
        "total_comentarios": total_comentarios,
        "total_posts_com_comentarios": total_posts,
        "top_produtos": produtos_top,
    }


def calcular_fila_info(conn) -> Dict[str, Any]:
    """
    Filas: tamanho, ritmo, tempo estimado para esvaziar, verificacoes/dia.

    Regra de monitoramento por idade (CLAUDE.md):
    - < 7 dias: a cada 10 min
    - > 90 dias: 1x/dia
    - > 120 dias: dia sim, dia não
    """
    # Tamanho da fila de verificação (posts ativos)
    cursor = conn.execute("""
        SELECT COUNT(*) as total FROM posts WHERE is_active = 1
    """)
    total = cursor.fetchone()["total"] if cursor else 0

    # Calcular verificacoes/dia baseado na idade média
    cursor = conn.execute("""
        SELECT AVG(julianday('now') - julianday(published_at_instagram)) as media
        FROM posts WHERE is_active = 1
    """)
    row = cursor.fetchone()
    media_dias = row["media"] if row else 0

    # Baseado na distribuição: posts <7d: 144 verificacoes/dia (10min cada)
    # posts 7-90d: 24/dia (1h cada) a 1/dia (172800s)
    # Simplificação: estimar por faixa
    cursor = conn.execute("""
        SELECT
            SUM(CASE WHEN julianday('now') - julianday(published_at_instagram) < 7 THEN 1 ELSE 0 END) as posts_novo,
            SUM(CASE WHEN julianday('now') - julianday(published_at_instagram) >= 7 AND julianday('now') - julianday(published_at_instagram) < 90 THEN 1 ELSE 0 END) as posts_medio,
            SUM(CASE WHEN julianday('now') - julianday(published_at_instagram) >= 90 THEN 1 ELSE 0 END) as posts_antigo
        FROM posts WHERE is_active = 1
    """)
    row = cursor.fetchone()
    posts_novo = row["posts_novo"] if row else 0
    posts_medio = row["posts_medio"] if row else 0
    posts_antigo = row["posts_antigo"] if row else 0

    # Verificações/dia: posts_novo: 144/dia; posts_medio: ~24/dia; posts_antigo: 1/dia
    posts_novo = posts_novo or 0
    posts_medio = posts_medio or 0
    posts_antigo = posts_antigo or 0
    verificacoes_dia = (posts_novo * 144) + (posts_medio * 24) + (posts_antigo * 1)

    # Tempo estimado para esvaziar: se cada post precisar de X verificacoes,
    # e cada verificação leva Y segundos (a cada 10 min = 600s por item de nova idade)
    # Estimativa simplificada
    if total > 0 and verificacoes_dia > 0:
        dias_estimado = max(0, (total / verificacoes_dia) * 1.5)
    else:
        dias_estimado = 0

    return {
        "tamanho": total,
        "verificacoes_por_dia": verificacoes_dia,
        "tempo_estimado_em_dias": round(dias_estimado, 1),
        "media_idade_dias": round(media_dias, 1) if media_dias else 0,
    }


def gerar_relatorio_completo() -> Dict[str, Any]:
    """
    Gera relatório completo: publicações + engajamento + filas.

    Chamada no encerramento seguro e também disponível via API.
    """
    conn = get_connection()
    try:
        rel_publicacoes = gerar_relatorio_publicacoes(conn)
        rel_engajamento = gerar_relatorio_engajamento(conn)
        rel_fila = calcular_fila_info(conn)

        return {
            "gerado_em": datetime.now().isoformat(),
            "publicacoes": rel_publicacoes,
            "engajamento": rel_engajamento,
            "filas": rel_fila,
        }
    finally:
        conn.close()


def gerar_relatorio_json() -> str:
    """Gera o relatório como JSON."""
    dados = gerar_relatorio_completo()
    return json.dumps(dados, indent=2, default=str)


def salvar_relatorio_caminho(caminho: str = "RELATORIO_FINAL.json") -> str:
    """
    Salva relatório em JSON no projeto.

    Args:
        caminho: Caminho de saída

    Returns:
        Caminho salvo
    """
    import os
    dados = gerar_relatorio_completo()
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, default=str)
    logger.info(f"Relatório salvo em {caminho}")
    return caminho


# --- Teste rápido ---

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("=== Teste de Relatórios ===")
    conn = get_connection()
    try:
        rel = gerar_relatorio_completo()
        print(f"Publicações: {len(rel['publicacoes'])}")
        print(f"Engajamento: média {rel['engajamento']['media_comentarios_por_post']} por post")
        print(f"Filas: tamanho {rel['filas']['tamanho']}, verificacoes/dia {rel['filas']['verificacoes_por_dia']}")
        print(f"Tempo estimado para esvaziar: {rel['filas']['tempo_estimado_em_dias']} dias")
    finally:
        conn.close()
