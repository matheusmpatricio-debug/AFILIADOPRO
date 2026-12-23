"""
Verificação de atualizações via GitHub.

DESATIVADO por padrão: o dono ainda não tem o repositório público.
Quando existir, basta preencher GITHUB_REPO abaixo com
"usuario/repositorio" e a release publicando um .zip + SHA-256.

Fluxo (conforme CLAUDE.md):
1. Consultar a última release no GitHub
2. Conferir o hash SHA-256 publicado junto da release antes de extrair
3. Substituir só os arquivos de código (CONFIG/ e DATABASE/ intactos)
"""

import json
import hashlib
import logging
import sys
import urllib.request
import zipfile
from pathlib import Path

logger = logging.getLogger(__name__)

# --- CONFIGURAÇÃO (preencher quando o repositório existir) ---
GITHUB_REPO = ""  # ex.: "usuario/afiliadopro" — vazio = verificação desligada
CHECK_TIMEOUT = 15  # segundos


def is_enabled() -> bool:
    """Verificação de atualização habilitada? (requer GITHUB_REPO)"""
    return bool(GITHUB_REPO)


def get_latest_release() -> dict | None:
    """
    Busca metadados da última release no GitHub.

    Retorna dict com tag_name, assets etc., ou None se indisponível.
    """
    if not is_enabled():
        logger.info("Verificação de atualização desligada (sem repositório configurado)")
        return None

    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(url, headers={"User-Agent": "AfiliadoPro-Updater"})
    try:
        with urllib.request.urlopen(req, timeout=CHECK_TIMEOUT) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        logger.warning(f"Não foi possível consultar releases: {e}")
        return None


def get_current_version() -> str:
    """Versão do código atual."""
    try:
        from src.config import AppConfig
        return AppConfig().version
    except Exception:
        return "0.0.0"


def verify_sha256(file_path: Path, expected_hash: str) -> bool:
    """
    Confere o hash SHA-256 de um arquivo baixado antes de extrair.

    Regra dura do CLAUDE.md: nunca extrair sem conferir o hash.
    """
    if not expected_hash:
        logger.error("SHA-256 esperado não fornecido; NÃO extraindo")
        return False
    try:
        sha = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                sha.update(chunk)
        actual = sha.hexdigest()
        if actual.lower() == expected_hash.lower():
            return True
        logger.error(f"SHA-256 não confere: esperado {expected_hash}, obtido {actual}")
        return False
    except Exception as e:
        logger.error(f"Erro ao calcular SHA-256: {e}")
        return False


def download_asset(url: str, dest: Path) -> bool:
    """Baixa arquivo da release para TEMP/."""
    dest.parent.mkdir(exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "AfiliadoPro-Updater"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp, open(dest, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
        return True
    except Exception as e:
        logger.error(f"Falha no download: {e}")
        return False


def extract_code_only(zip_path: Path, project_root: Path) -> bool:
    """
    Extrai a release substituindo apenas arquivos de código.

    PROTEÇÃO: nunca tocar em CONFIG/, DATABASE/, BACKUPS/, TEMP/
    (atualização release substitui só código — regra do CLAUDE.md).
    """
    protected = {"CONFIG", "DATABASE", "BACKUPS", "TEMP"}
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for info in zf.infolist():
                name = info.filename
                # Normalizar e checar pasta raiz do item
                parts = Path(name).parts
                if not parts:
                    continue
                if parts[0] in protected:
                    continue  # pular dados do usuário
                if ".." in parts or name.startswith("/"):
                    continue  # segurança: nada fora do projeto
                target = project_root / name
                if info.is_dir():
                    target.mkdir(exist_ok=True)
                else:
                    target.parent.mkdir(exist_ok=True)
                    target.write_bytes(zf.read(name))
        return True
    except Exception as e:
        logger.error(f"Falha ao extrair: {e}")
        return False


def check_and_update(interactive: bool = True) -> bool:
    """
    Verifica atualização e aplica se disponível.

    Retorna True se atualizou (o launcher deve reiniciar o programa).
    """
    release = get_latest_release()
    if release is None:
        if interactive:
            print("Sem verificação de atualização (repositório não configurado).")
        return False

    latest = release.get("tag_name", "").lstrip("v")
    current = get_current_version()

    if latest <= current:
        if interactive:
            print(f"Versão atual ({current}) já é a mais recente.")
        return False

    print(f"Nova versão disponível: {latest} (atual: {current})")

    # Procurar asset .zip e arquivo de hash
    zip_url = None
    expected_hash = None
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        if name.endswith(".zip"):
            zip_url = asset.get("browser_download_url")
        elif name.endswith(".sha256") or name.endswith(".txt"):
            # baixar conteúdo do hash
            try:
                req = urllib.request.Request(
                    asset.get("browser_download_url"),
                    headers={"User-Agent": "AfiliadoPro-Updater"})
                with urllib.request.urlopen(req, timeout=CHECK_TIMEOUT) as resp:
                    expected_hash = resp.read().decode().strip().split()[0]
            except Exception:
                pass

    if not zip_url:
        logger.error("Release sem .zip de código; nada a fazer")
        return False

    if not expected_hash:
        logger.error("Release sem SHA-256; por segurança NÃO atualizar")
        return False

    # Baixar e conferir hash
    tmp_zip = Path.cwd() / "TEMP" / f"update-{latest}.zip"
    if not download_asset(zip_url, tmp_zip):
        return False

    if not verify_sha256(tmp_zip, expected_hash):
        # Hash inválido: NÃO extrair (regra dura)
        tmp_zip.unlink(missing_ok=True)
        return False

    print("SHA-256 confere. Extraindo código novo (CONFIG/ e DATABASE/ intactos)...")
    if extract_code_only(tmp_zip, Path.cwd()):
        tmp_zip.unlink(missing_ok=True)
        print("Atualização aplicada. REINICIE o programa.")
        return True
    return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    updated = check_and_update()
    sys.exit(0 if updated else 1)
