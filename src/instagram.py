"""
Conector Instagram Graph API - publicação via containers.

Fluxo:
1. Criar container com mídia em URL pública HTTPS
2. Aguardar processamento (status: SUCCESS)
3. Publicar o container
4. Consultar content_publishing_limit para respeitar limites

Importante: nunca fixar o número de posts no código — consultar o
endpoint `content_publishing_limit` a cada ação.
"""

import json
import logging
import time
import urllib.request
import urllib.error
from typing import Optional, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class InstagramClient:
    """Cliente para Meta Graph API de Instagram."""

    BASE_URL = "https://graph.facebook.com/v19.0"

    def __init__(self, access_token: str):
        self.access_token = access_token
        self.base_url = self.BASE_URL

    def _api_url(self, endpoint: str) -> str:
        return f"{self.base_url}/{endpoint}"

    def _request(self, method: str, params: Dict[str, Any], timeout: int = 30) -> Dict[str, Any]:
        """Faz requisição HTTP para a Meta API."""
        url = self._api_url(method)
        query_string = "&".join(f"{k}={v}" for k, v in params.items())
        full_url = f"{url}?{query_string}"

        req = urllib.request.Request(full_url, headers={
            "Authorization": f"Bearer {self.access_token}",
            "User-Agent": "AfiliadoPro/1.0",
            "Content-Type": "application/json",
        })

        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            error_body = e.read().decode()
            logger.error(f"Instagram API HTTP {e.code}: {error_body}")
            raise InstagramAPIError(f"HTTP {e.code}: {error_body}")
        except Exception as e:
            logger.exception(f"Erro na requisição Instagram: {e}")
            raise InstagramAPIError(str(e))

    def check_token(self) -> bool:
        """Verifica se o token é válido."""
        try:
            result = self._request("me", {"fields": "id,username"})
            return "id" in result
        except Exception as e:
            logger.error(f"Token inválido: {e}")
            return False

    def get_content_publishing_limit(self) -> Optional[Dict[str, Any]]:
        """
        Consulta o limite de posts por 24h via content_publishing_limit.

        Regra dura do CLAUDE.md: nunca fixar o número no código.
        """
        try:
            result = self._request(
                "content_publishing_limit",
                {
                    "fields": "remaining,route_info,config",
                }
            )
            return result
        except InstagramAPIError as e:
            logger.warning(f"content_publishing_limit indisponível: {e}")
            return None

    def create_container(
        self,
        image_url: str,
        media_type: str = "IMAGE",
        caption: Optional[str] = None,
    ) -> str:
        """
        Cria container de mídia.

        Args:
            image_url: URL pública HTTPS da imagem
            media_type: 'IMAGE' ou 'VIDEO'
            caption: Legenda do post

        Returns:
            ID do container.
        """
        params = {
            "creation_media": media_type.upper(),
            "image_url": image_url,
        }
        if caption:
            params["caption"] = caption[:1024]

        result = self._request("media_containers", params=params)
        container_id = result.get("id")
        if not container_id:
            raise InstagramAPIError(f"Container não criado: {result}")
        return container_id

    def wait_for_container(self, container_id: str, timeout: int = 60) -> Optional[Dict[str, Any]]:
        """
        Aguarda o container processar (status SUCCESS/FAILED).

        Returns:
            Dados do container (ou None se timeout).
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                result = self._request("media_containers", params={
                    "fields": "status",
                    "media_container_ids": container_id,
                })
            except InstagramAPIError:
                break

            for r in result:
                if r.get("status") == "SUCCESS":
                    return r
                if r.get("status") == "FAILED":
                    raise InstagramAPIError(f"Container falhou: {r}")

            time.sleep(2)

        return None

    def publish_container(self, container_id: str) -> bool:
        """
        Publica o container.

        Returns:
            True se publicado.
        """
        try:
            result = self._request("media_containers_publish", params={
                "creation_ids": container_id,
            })
            return "id" in result
        except Exception as e:
            logger.error(f"Erro ao publicar container: {e}")
            raise

    def get_media_container(self, container_id: str) -> Dict[str, Any]:
        """Retorna detalhes do container."""
        result = self._request("media_containers", params={
            "fields": "id,status,media_url",
            "media_container_ids": container_id,
        })
        return result[0] if result else {}


class InstagramAPIError(Exception):
    """Erro da API do Instagram."""


# --- Função de conveniência ---

def publish_via_cloudinary(
    access_token: str,
    image_url: str,
    caption: str,
    media_type: str = "IMAGE",
) -> Optional[str]:
    """
    Publica imagem via Cloudinary (URL pública) no Instagram.

    Fluxo simplificado para teste:
    1. Criar container com image_url
    2. Aguardar sucesso
    3. Publicar container
    4. Retornar ID do post (external_id)

    Returns:
        external_id do post, ou None.
    """
    client = InstagramClient(access_token)

    # 1. Criar container
    try:
        container_id = client.create_container(image_url, media_type, caption)
    except Exception as e:
        logger.error(f"Falha ao criar container: {e}")
        raise

    # 2. Aguardar processamento
    try:
        container = client.wait_for_container(container_id)
    except Exception as e:
        logger.error(f"Container falhou: {e}")
        raise

    if not container:
        raise InstagramAPIError(f"Timeout esperando container {container_id}")

    # 3. Publicar container
    try:
        client.publish_container(container_id)
    except Exception as e:
        raise

    return container.get("id") or container_id


if __name__ == "__main__":
    print("Módulo Instagram pronto.")
    print("Requer: access_token do Instagram (Standard Access)")