"""
Gestor de Token Meta - Etapa 5.

Renovação automática do token de longa duração do Instagram.

Regras (CLAUDE.md):
- Token de longa duração dura 60 dias
- A partir do dia 45: tentar renovar automaticamente pela API
  - Sucesso: aviso no sininho
  - Falha: notificar a partir de 10 dias restantes
- Na tela da chave Meta: link direto para Meta Developers + passo a passo
"""

import json
import logging
import time
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

from src.database import get_connection, add_notification
from src.config import load_config

logger = logging.getLogger(__name__)

META_TOKEN_URL = "https://graph.facebook.com/v19.0/oauth/access_token"


class MetaTokenManager:
    """Gerencia renovação do token Meta (Instagram)."""

    def __init__(self, config_manager=None):
        self.config = config_manager or load_config()

    def _get_credentials(self) -> Dict[str, Optional[str]]:
        """Obtém credenciais do app Meta do config."""
        # O app_id e app_secret do app Meta precisam estar no config
        # Podem vir de settings específicos ou de variáveis de ambiente
        return {
            "app_id": getattr(self.config.settings.instagram, "meta_app_id", None),
            "app_secret": getattr(self.config.settings.instagram, "meta_app_secret", None),
            "access_token": self.config.settings.instagram.access_token,
        }

    def verificar_token(self) -> Dict[str, Any]:
        """
        Verifica status do token atual.

        Returns:
            dict com: valido, dias_restantes, expira_em, precisa_renovar
        """
        creds = self._get_credentials()
        token = creds.get("access_token")

        if not token:
            return {
                "valido": False,
                "dias_restantes": 0,
                "expira_em": None,
                "precisa_renovar": True,
                "erro": "Token não configurado",
            }

        # Verificar expiração via debug_token
        try:
            info = self._debug_token(token)
            if info and "data" in info:
                data = info["data"]
                expires_at = data.get("expires_at")
                is_valid = data.get("is_valid", False)

                if expires_at:
                    exp_dt = datetime.fromtimestamp(expires_at)
                    dias = (exp_dt - datetime.now()).days

                    return {
                        "valido": is_valid,
                        "dias_restantes": dias,
                        "expira_em": exp_dt.isoformat(),
                        "precisa_renovar": dias <= 45,
                        "data_expiracao": exp_dt,
                    }

        except Exception as e:
            logger.warning(f"Não foi possível verificar token via debug_token: {e}")

        # Fallback: usar token_expires_at salvo
        expires_str = self.config.settings.instagram.token_expires_at
        if expires_str:
            try:
                exp_dt = datetime.fromisoformat(expires_str)
                dias = (exp_dt - datetime.now()).days
                return {
                    "valido": True,
                    "dias_restantes": dias,
                    "expira_em": expires_str,
                    "precisa_renovar": dias <= 45,
                    "data_expiracao": exp_dt,
                }
            except Exception:
                pass

        return {
            "valido": True,  # assume válido se não sabe
            "dias_restantes": None,
            "expira_em": None,
            "precisa_renovar": False,
            "erro": "Não foi possível determinar expiração",
        }

    def _debug_token(self, token: str) -> Optional[Dict]:
        """Chama debug_token da Meta para verificar expiração."""
        creds = self._get_credentials()
        app_id = creds.get("app_id")
        app_secret = creds.get("app_secret")

        if not (app_id and app_secret):
            return None

        params = {
            "input_token": token,
            "access_token": f"{app_id}|{app_secret}",
        }

        url = f"https://graph.facebook.com/v19.0/debug_token?input_token={token}&access_token={app_id}|{app_secret}"
        req = urllib.request.Request(url, headers={"User-Agent": "AfiliadoPro"})

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode())
        except Exception as e:
            logger.error(f"Erro no debug_token: {e}")
            return None

    def renovar_token(self) -> Optional[str]:
        """
        Tenta renovar o token de longa duração via API.

        Fluxo: troca o token atual (long-lived) por um novo long-lived.
        Requer: app_id, app_secret, token atual.

        Returns:
            Novo token se sucesso, None se falha.
        """
        creds = self._get_credentials()
        app_id = creds.get("app_id")
        app_secret = creds.get("app_secret")
        current_token = creds.get("access_token")

        if not all([app_id, app_secret, current_token]):
            logger.error("Credenciais incompletas para renovação (app_id, app_secret, token)")
            return None

        # Endpoint de renovação
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": current_token,
        }

        query_string = "&".join(f"{k}={v}" for k, v in params.items())
        url = f"{META_TOKEN_URL}?{query_string}"

        req = urllib.request.Request(url, headers={"User-Agent": "AfiliadoPro"})

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            error_body = e.read().decode()
            logger.error(f"Renovação token falhou HTTP {e.code}: {error_body}")
            return None
        except Exception as e:
            logger.exception(f"Erro na renovação de token: {e}")
            return None

        new_token = result.get("access_token")
        expires_in = result.get("expires_in")  # segundos

        if new_token:
            # Salvar novo token
            self._salvar_token(new_token, expires_in)
            logger.info(f"Token renovado com sucesso! Expira em {expires_in // 86400} dias")
            return new_token

        return None

    def _salvar_token(self, token: str, expires_in: int):
        """Salva novo token no config e banco."""
        exp_dt = datetime.now() + timedelta(seconds=expires_in)

        # Atualizar config em memória
        self.config.settings.instagram.access_token = token
        self.config.settings.instagram.token_expires_at = exp_dt.isoformat()

        # Persistir no banco
        conn = get_connection()
        try:
            with conn:
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
                    ("instagram_access_token", token),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
                    ("instagram_token_expires_at", exp_dt.isoformat()),
                )
        finally:
            conn.close()

        # Notificar sucesso
        add_notification(conn, "success", "Token Meta renovado",
                         f"Novo token válido até {exp_dt.strftime('%d/%m/%Y')}")

    def verificar_e_renovar(self) -> bool:
        """
        Verifica token e renova se necessário (chamada periódica).

        - Dia 45+: tenta renovar
        - Sucesso: aviso no sininho
        - Falha: notifica se < 10 dias restantes

        Returns:
            True se token válido (renovado ou já OK), False se falhou crítico.
        """
        status = self.verificar_token()
        dias = status.get("dias_restantes")

        logger.info(f"Token Meta: {dias} dias restantes" if dias else "Token Meta: expiração desconhecida")

        if dias is not None and dias <= 10:
            # Crítico: menos de 10 dias
            add_notification(None, "error", "Token Meta expira em breve!",
                             f"Token expira em {dias} dias. Gere novo em: "
                             f"https://developers.facebook.com/apps")
            # Tentar renovar mesmo assim
            novo = self.renovar_token()
            return novo is not None

        if dias is not None and dias <= 45:
            # Entre 10 e 45 dias: tentar renovar
            novo = self.renovar_token()
            if novo:
                add_notification(None, "success", "Token Meta renovado automaticamente",
                                 "Novo token válido por ~60 dias. Nenhuma ação necessária.")
                return True
            else:
                add_notification(None, "warning", "Falha ao renovar token Meta",
                                 f"Token expira em {dias} dias. Tente novamente amanhã ou "
                                 f"gere manualmente em: https://developers.facebook.com/apps")
                return True  # token ainda válido por enquanto

        return True  # token OK (mais de 45 dias)


def iniciar_verificacao_token(config_manager=None, intervalo_horas: int = 6) -> None:
    """
    Inicia thread de verificação periódica do token Meta.

    Args:
        config_manager: ConfigManager
        intervalo_horas: Intervalo entre verificações (padrão: 6h)
    """
    import threading

    manager = MetaTokenManager(config_manager)

    def _loop():
        while True:
            try:
                manager.verificar_e_renovar()
            except Exception as e:
                logger.error(f"Erro na verificação periódica do token: {e}")
            time.sleep(intervalo_horas * 3600)

    thread = threading.Thread(target=_loop, daemon=True)
    thread.start()
    logger.info(f"Verificação periódica de token Meta iniciada (cada {intervalo_horas}h)")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    print("=== Teste Token Manager ===")
    manager = MetaTokenManager()

    # Verificar token atual
    status = manager.verificar_token()
    print(f"Token válido: {status['valido']}")
    print(f"Dias restantes: {status['dias_restantes']}")
    print(f"Precisa renovar: {status['precisa_renovar']}")
    print(f"Expira em: {status['expira_em']}")

    if status['precisa_renovar']:
        print("\nTentando renovar...")
        novo = manager.renovar_token()
        if novo:
            print(f"Novo token: {novo[:20]}...")
        else:
            print("Falha na renovação")