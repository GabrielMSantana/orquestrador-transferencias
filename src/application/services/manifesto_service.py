"""Manifesto de arquivos processados, com assinatura remota e SHA-256.

Usado quando o credor publica arquivos com o MESMO nome todos os dias (sem
data no nome). O nome sozinho nao serve para saber se o arquivo ja foi
copiado, entao cada copia gera uma linha JSON no manifesto (na propria pasta
de destino) com:

- assinatura remota: nome | tamanho | mtime no servidor do credor
- sha256 do arquivo gravado no destino
- nome original e nome gerado (com data/hora quando o nome nao tem data)
"""

import hashlib
import json
import os
import re
from datetime import date, datetime

from src.domain.interfaces.storage_client import StorageClient
from src.shared.log_config import obter_logger

log = obter_logger(__name__)

TAMANHO_BUFFER_HASH = 8 * 1024 * 1024


def gerar_assinatura_remota(nome_arquivo: str, tamanho_bytes: int, mtime: float) -> str:
    """Gera assinatura unica para o arquivo remoto."""
    return f"{nome_arquivo}|{tamanho_bytes}|{int(mtime)}"


def calcular_sha256(storage: StorageClient, caminho_arquivo: str) -> str:
    """Calcula SHA-256 de um arquivo do destino lendo em blocos de 8 MB."""
    hasher = hashlib.sha256()
    with storage.abrir_arquivo(caminho_arquivo, "rb") as arquivo:
        while True:
            bloco = arquivo.read(TAMANHO_BUFFER_HASH)
            if not bloco:
                break
            hasher.update(bloco)
    return hasher.hexdigest()


def carregar_manifesto(
    storage: StorageClient,
    caminho_manifesto: str,
    data_referencia: date | None = None,
) -> tuple[set[str], set[str], dict[str, int]]:
    """Carrega o manifesto do dia.

    Retorna:
        (assinaturas, hashes, mtime por nome original). So entram registros
        processados na data de referencia (padrao: hoje).
    """
    assinaturas = set()
    hashes = set()
    mtimes = {}
    data_referencia = data_referencia or date.today()
    try:
        with storage.abrir_arquivo(caminho_manifesto, "rb") as arquivo:
            linhas = arquivo.read().decode("utf-8").splitlines()
    except FileNotFoundError:
        return assinaturas, hashes, mtimes
    except OSError as erro:
        log.warning(f"[AVISO] Nao foi possivel ler manifesto {caminho_manifesto}: {erro}")
        return assinaturas, hashes, mtimes

    for linha in linhas:
        try:
            registro = json.loads(linha.strip())
        except json.JSONDecodeError:
            continue
        processado_em = registro.get("processado_em")
        if processado_em and datetime.fromisoformat(processado_em).date() != data_referencia:
            continue
        if registro.get("assinatura_remota"):
            assinaturas.add(registro["assinatura_remota"])
        if registro.get("sha256"):
            hashes.add(registro["sha256"])
        if registro.get("nome_original") and registro.get("mtime_remoto") is not None:
            mtimes[registro["nome_original"]] = int(registro["mtime_remoto"])

    return assinaturas, hashes, mtimes


def registrar_manifesto(
    storage: StorageClient,
    caminho_manifesto: str,
    assinatura: str,
    sha256: str,
    nome_original: str,
    nome_gerado: str,
    mtime: int,
) -> None:
    """Acrescenta um arquivo processado ao manifesto (uma linha JSON)."""
    registro = {
        "assinatura_remota": assinatura,
        "sha256": sha256,
        "nome_original": nome_original,
        "nome_gerado": nome_gerado,
        "mtime_remoto": mtime,
        "modificado_remoto_em": datetime.fromtimestamp(mtime).isoformat(timespec="seconds"),
        "processado_em": datetime.now().isoformat(timespec="seconds"),
    }
    with storage.abrir_arquivo(caminho_manifesto, "ab") as arquivo:
        arquivo.write((json.dumps(registro, ensure_ascii=True) + "\n").encode("utf-8"))


def nome_arquivo_contem_data(nome_arquivo: str) -> bool:
    """Verifica se o nome ja contem uma data AAAAMMDD."""
    nome_base = os.path.splitext(os.path.basename(nome_arquivo))[0]
    return bool(re.search(r"(?<!\d)(\d{8})(?!\d)", nome_base))


def gerar_nome_com_timestamp(nome_arquivo: str, data_hora_remota: datetime) -> str:
    """Adiciona data e hora da modificacao remota ao nome do arquivo."""
    nome_base, extensao = os.path.splitext(nome_arquivo)
    return f"{nome_base}_{data_hora_remota.strftime('%Y%m%d_%H%M%S')}{extensao}"
