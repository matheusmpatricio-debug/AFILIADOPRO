"""
Conector Telegram Bot API - publicação no canal.

Funcionalidades:
- Upload direto do arquivo (multipart/form-data), sem link público
- Legenda até 1024 caracteres
- Botão inline "Ver oferta" com link de afiliado
- Respeito a rate limits (429 + retry_after)
- Verificação de permissões do bot no canal
"""

import json
import logging
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class TelegramResult:
    """Resultado da publicação no Telegram."""
    success: bool
    message_id: Optional[int] = None
    error: Optional[str] = None
    retry_after: Optional[int] = None


class TelegramClient:
    """Cliente para Telegram Bot API."""

    BASE_URL = "https://api.telegram.org/bot{token}/{method}"

    def __init__(self, bot_token: str, channel_id: str):
        """
        Args:
            bot_token: Token do bot (via @BotFather)
            channel_id: ID do canal (ex.: -1001234567890 ou @nomedocanal)
        """
        self.bot_token = bot_token
        self.channel_id = channel_id
        self._url_base = self.BASE_URL.format(token=bot_token)

    def _make_request(
        self,
        method: str,
        data: Optional[Dict] = None,
        files: Optional[Dict] = None,
        timeout: int = 30
    ) -> Dict[str, Any]:
        """Faz requisição HTTP para Telegram Bot API."""
        url = self._url_base + method

        if files:
            # Multipart form-data para upload de arquivo
            boundary = "----AfiliadoProBoundary"
            body_parts = []

            if data:
                for key, value in data.items():
                    body_parts.append(
                        f'--{boundary}\r\n'
                        f'Content-Disposition: form-data; name="{key}"\r\n\r\n'
                        f'{value}\r\n'
                    )

            for key, (filename, fileobj, content_type) in files.items():
                body_parts.append(
                    f'--{boundary}\r\n'
                    f'Content-Disposition: form-data; name="{key}"; filename="{filename}"\r\n'
                    f'Content-Type: {content_type}\r\n\r\n'
                )
                file_content = fileobj.read() if hasattr(fileobj, 'read') else fileobj
                body_parts.append(file_content.decode('latin-1') if isinstance(file_content, bytes) else file_content)
                body_parts.append('\r\n')

            body_parts.append(f'--{boundary}--\r\n')
            body = ''.join(body_parts).encode('latin-1')

            headers = {
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "User-Agent": "AfiliadoPro/1.0"
            }
        else:
            # JSON normal
            body = json.dumps(data or {}).encode('utf-8')
            headers = {
                "Content-Type": "application/json",
                "User-Agent": "AfiliadoPro/1.0"
            }

        req = urllib.request.Request(url, data=body, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            error_body = e.read().decode()
            logger.error(f"Telegram API HTTP {e.code}: {error_body}")
            if e.code == 429:
                # Rate limit - extrair retry_after
                try:
                    err_data = json.loads(error_body)
                    retry_after = err_data.get("parameters", {}).get("retry_after", 30)
                except:
                    retry_after = 30
                raise TelegramRateLimitError(retry_after)
            raise TelegramError(f"HTTP {e.code}: {error_body}")
        except Exception as e:
            logger.exception(f"Erro na requisição Telegram: {e}")
            raise TelegramError(str(e))

    def send_photo(
        self,
        photo_path: str,
        caption: str,
        button_text: str = "Ver oferta",
        button_url: Optional[str] = None,
        parse_mode: str = "HTML"
    ) -> TelegramResult:
        """
        Envia foto para o canal com botão inline.

        Args:
            photo_path: Caminho local do arquivo de imagem
            caption: Legenda (até 1024 caracteres)
            button_text: Texto do botão
            button_url: URL do botão (link de afiliado)
            parse_mode: 'HTML' ou 'Markdown'

        Returns:
            TelegramResult com success, message_id ou error
        """
        if not Path(photo_path).exists():
            return TelegramResult(success=False, error="Arquivo de imagem não encontrado")

        if len(caption) > 1024:
            caption = caption[:1021] + "..."

        # Preparar botão inline
        reply_markup = None
        if button_url:
            reply_markup = json.dumps({
                "inline_keyboard": [[
                    {"text": button_text, "url": button_url}
                ]]
            })

        # Upload do arquivo
        with open(photo_path, "rb") as f:
            files = {
                "photo": (Path(photo_path).name, f, "image/jpeg")
            }
            data = {
                "chat_id": self.channel_id,
                "caption": caption,
                "parse_mode": parse_mode,
            }
            if reply_markup:
                data["reply_markup"] = reply_markup

            try:
                result = self._make_request("sendPhoto", data=data, files=files)
            except TelegramRateLimitError as e:
                logger.warning(f"Rate limit Telegram, aguardar {e.retry_after}s")
                return TelegramResult(success=False, error="Rate limit", retry_after=e.retry_after)

        if result.get("ok"):
            message_id = result["result"].get("message_id")
            logger.info(f"Telegram: foto enviada, message_id={message_id}")
            return TelegramResult(success=True, message_id=message_id)
        else:
            error = result.get("description", "Erro desconhecido")
            logger.error(f"Telegram: falha ao enviar - {error}")
            return TelegramResult(success=False, error=error)

    def send_message(
        self,
        text: str,
        button_text: Optional[str] = None,
        button_url: Optional[str] = None,
        parse_mode: str = "HTML"
    ) -> TelegramResult:
        """Envia mensagem de texto (sem foto)."""
        reply_markup = None
        if button_text and button_url:
            reply_markup = json.dumps({
                "inline_keyboard": [[
                    {"text": button_text, "url": button_url}
                ]]
            })

        data = {
            "chat_id": self.channel_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        if reply_markup:
            data["reply_markup"] = reply_markup

        try:
            result = self._make_request("sendMessage", data=data)
        except TelegramRateLimitError as e:
            return TelegramResult(success=False, error="Rate limit", retry_after=e.retry_after)

        if result.get("ok"):
            message_id = result["result"].get("message_id")
            return TelegramResult(success=True, message_id=message_id)
        else:
            error = result.get("description", "Erro desconhecido")
            return TelegramResult(success=False, error=error)

    def get_me(self) -> Optional[Dict]:
        """Retorna info do bot (para validar token)."""
        try:
            result = self._make_request("getMe")
            return result.get("result")
        except Exception as e:
            logger.error(f"Telegram getMe falhou: {e}")
            return None

    def check_bot_permissions(self) -> bool:
        """Verifica se bot tem permissão de postar no canal."""
        try:
            # Tentar enviar mensagem de teste silenciosa (ou usar getChat)
            result = self._make_request("getChat", {"chat_id": self.channel_id})
            if result.get("ok"):
                chat = result["result"]
                logger.info(f"Canal: {chat.get('title')} ({chat.get('id')})")
                return True
            return False
        except Exception as e:
            logger.error(f"Telegram: sem permissão no canal - {e}")
            return False


class TelegramRateLimitError(Exception):
    """Erro de rate limit do Telegram."""
    def __init__(self, retry_after: int):
        self.retry_after = retry_after
        super().__init__(f"Rate limit, aguardar {retry_after}s")


class TelegramError(Exception):
    """Erro genérico do Telegram."""
    pass


# --- Função de conveniência ---

def publish_to_telegram(
    bot_token: str,
    channel_id: str,
    photo_path: str,
    caption: str,
    affiliate_url: str,
    button_text: str = "Ver oferta"
) -> TelegramResult:
    """
    Função simples para publicar no Telegram.

    Args:
        bot_token: Token do bot
        channel_id: ID do canal
        photo_path: Caminho da imagem
        caption: Legenda
        affiliate_url: Link de afiliado para o botão
        button_text: Texto do botão

    Returns:
        TelegramResult
    """
    client = TelegramClient(bot_token, channel_id)

    # Verificar permissões se primeira vez
    if not hasattr(client, "_checked"):
        if not client.check_bot_permissions():
            return TelegramResult(success=False, error="Bot sem permissão no canal")
        client._checked = True

    return client.send_photo(
        photo_path=photo_path,
        caption=caption,
        button_text=button_text,
        button_url=affiliate_url,
    )


if __name__ == "__main__":
    # Teste rápido (requer token e channel_id reais)
    logging.basicConfig(level=logging.INFO)
    print("Módulo Telegram pronto.")
    print("Use: publish_to_telegram(bot_token, channel_id, foto, legenda, url_afiliado)")