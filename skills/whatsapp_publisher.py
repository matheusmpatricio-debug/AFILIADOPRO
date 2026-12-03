"""skills/whatsapp_publisher.py - preparado para o futuro (desativado)."""
import os

ENABLED = os.getenv("WHATSAPP_ENABLED", "false").lower() == "true"


def publish(product, caption, media_path, slot):
    if not ENABLED:
        print("[WhatsApp] Módulo DESATIVADO (WHATSAPP_ENABLED=false).")
        return {"status": "desativado", "note": "Habilitar via API"}
    token = os.getenv("WHATSAPP_TOKEN")
    phone_id = os.getenv("WHATSAPP_PHONE_ID")
    if not token or not phone_id:
        return {"status": "erro", "error_message": "CHAVES WHATSAPP ausentes"}
    # Stub: chamar WhatsApp Business Cloud API ou Evolution API.
    return {"status": "pending", "note": "ateway a ser conectado"}


if __name__ == "__main__":
    from core.constants import MOCK_PRODUCTS
    p = MOCK_PRODUCTS[0]
    print(publish(p, "Teste", "test.png", {"channel": "whatsapp", "hour": 8}))
