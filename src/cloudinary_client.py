"""
Cliente Cloudinary - URL pública temporária para mídia do Instagram.

O Instagram precisa de URL HTTPS pública para criar container de mídia.
Usamos Cloudinary (plano gratuito) para subir JPEG/vídeo temporário,
passar URL para a Meta, manter até confirmar publicação, depois apagar.
Limpeza diária em TEMP/.
"""

import json
import logging
import os
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class CloudinaryClient:
    """Cliente para upload temporário no Cloudinary."""

    def __init__(self, cloud_name: str, api_key: str, api_secret: str):
        self.cloud_name = cloud_name
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = f"https://api.cloudinary.com/v1_1/{cloud_name}"

    def upload_image(
        self,
        file_path: str,
        public_id: Optional[str] = None,
        folder: str = "afiliadopro",
        resource_type: str = "image"
    ) -> Optional[str]:
        """
        Faz upload de imagem para Cloudinary e retorna URL pública.

        Args:
            file_path: Caminho local do arquivo
            public_id: ID público opcional (para sobrescrever/deletar depois)
            folder: Pasta no Cloudinary
            resource_type: 'image' ou 'video'

        Returns:
            URL pública segura (https) ou None se falhar.
        """
        path = Path(file_path)
        if not path.exists():
            logger.error(f"Arquivo não encontrado: {file_path}")
            return None

        # Assinar a requisição
        timestamp = int(time.time())
        params = {
            "timestamp": timestamp,
            "folder": folder,
            "resource_type": resource_type,
        }
        if public_id:
            params["public_id"] = public_id

        # Gerar assinatura SHA-1
        import hashlib
        sorted_params = sorted(params.items())
        query_string = "&".join(f"{k}={v}" for k, v in sorted_params)
        signature = hashlib.sha1(f"{query_string}{self.api_secret}".encode()).hexdigest()

        # Montar multipart/form-data
        boundary = "----AfiliadoProCloudinaryBoundary"
        body_parts = []

        for key, value in params.items():
            body_parts.append(
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{key}"\r\n\r\n'
                f"{value}\r\n"
            )
        body_parts.append(f"--{boundary}\r\n")
        body_parts.append(f'api_key={self.api_key}&signature={signature}\r\n')

        body_parts.append(
            f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
            f"Content-Type: image/jpeg\r\n\r\n"
        )

        with open(path, "rb") as f:
            file_content = f.read()
        body_parts.append(file_content.decode("latin-1"))
        body_parts.append("\r\n")
        body_parts.append(f"--{boundary}--\r\n")

        body = "".join(body_parts).encode("latin-1")
        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        }

        url = f"{self.base_url}/upload"
        req = urllib.request.Request(url, data=body, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            error_body = e.read().decode()
            logger.error(f"Cloudinary upload falhou HTTP {e.code}: {error_body}")
            return None
        except Exception as e:
            logger.exception(f"Erro no upload Cloudinary: {e}")
            return None

        if result.get("secure_url"):
            logger.info(f"Cloudinary: upload OK - {result['secure_url']}")
            return result["secure_url"]
        else:
            logger.error(f"Cloudinary: resposta inesperada - {result}")
            return None

    def delete_image(self, public_id: str) -> bool:
        """
        Deleta imagem do Cloudinary.

        Requer autenticação com api_key + api_secret + timestamp assinado.
        """
        timestamp = int(time.time())
        params = {
            "timestamp": timestamp,
            "public_ids": public_id,
        }

        import hashlib
        sorted_params = sorted(params.items())
        query_string = "&".join(f"{k}={v}" for k, v in sorted_params)
        signature = hashlib.sha1(f"{query_string}{self.api_secret}".encode()).hexdigest()

        body = (
            f"api_key={self.api_key}"
            f"&public_ids={public_id}"
            f"&signature={signature}"
            f"&timestamp={timestamp}"
        )

        url = f"{self.base_url}/delete_by_token"
        headers = {"Content-Type": "application/x-www-form-urlencoded"}

        # O endpoint delete precisa de autenticação básica ou token assinado
        # Simplificado: usar destroy com assinatura
        req = urllib.request.Request(
            f"{self.base_url}/destroy",
            data=body.encode(),
            headers=headers,
        )

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode())
                return result.get("result") == "ok"
        except Exception as e:
            logger.warning(f"Cloudinary delete falhou (pode ser normal): {e}")
            return False


def create_temporary_url(
    cloud_name: str,
    api_key: str,
    api_secret: str,
    file_path: str,
    produto_title: str,
    tipo: str = "feed",
) -> Optional[str]:
    """
    Função de conveniência para criar URL temporária.

    Gera public_id baseado no produto + tipo + timestamp para evitar colisão.
    """
    from datetime import datetime

    client = CloudinaryClient(cloud_name, api_key, api_secret)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe_title = "".join(c for c in str(produto_title) if c.isalnum() or c in " -_")[:30]
    public_id = f"afiliadopro/{tipo}/{safe_title}-{timestamp}"

    return client.upload_image(
        file_path=file_path,
        public_id=public_id,
    )


if __name__ == "__main__":
    print("Módulo Cloudinary pronto.")
    print("Requer: cloud_name, api_key, api_secret")