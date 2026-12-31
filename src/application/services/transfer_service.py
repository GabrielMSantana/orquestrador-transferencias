"""Funcoes para copiar e organizar arquivos."""

import os
import shutil
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from re import Pattern
from typing import BinaryIO

from src.domain.interfaces.remote_file_client import RemoteFileClient
from src.domain.interfaces.storage_client import StorageClient
from src.shared.caminhos import montar_caminho_smb, pasta_do_caminho
from src.shared.log_config import obter_logger

log = obter_logger(__name__)

TAMANHO_BUFFER = 1024 * 1024 * 8


def obter_prefixo_arquivo(nome_arquivo: str) -> str:
    """Pega o nome do arquivo sem a extensao."""
    return os.path.splitext(nome_arquivo)[0]


def arquivo_ja_processado(nome_arquivo: str, arquivos_existentes: list[str]) -> bool:
    """Verifica se o arquivo ja existe no destino usando prefixo.

    Ex.: "20260101_REMESSA_X.zip" conta como processado se o destino ja tem
    "20260101_REMESSA_X.csv" (o ZIP foi extraido e removido).
    """
    prefixo = obter_prefixo_arquivo(nome_arquivo)
    return any(
        arquivo.lower().startswith(prefixo.lower())
        for arquivo in arquivos_existentes
    )


def gerar_caminho_temporario(destino: str) -> str:
    """Gera um caminho temporario unico na mesma pasta do arquivo final.

    O nome comeca com ponto para nunca ser confundido com o arquivo final na
    checagem por prefixo, e e curto para nao estourar o limite de 260
    caracteres de caminho do Windows.
    """
    return montar_caminho_smb(pasta_do_caminho(destino), f".{uuid.uuid4().hex[:12]}.tmp")


@contextmanager
def gravar_atomico(storage: StorageClient, destino: str) -> Iterator[BinaryIO]:
    """Abre o destino para escrita sem expor o arquivo pela metade.

    Grava num temporario e so troca pelo nome final quando o bloco termina sem
    erro. Se a origem ou a rede cair no meio, o temporario e apagado e o nome
    final nao aparece, entao a proxima rodada busca o arquivo de novo.
    """
    temporario = gerar_caminho_temporario(destino)
    try:
        with storage.gerar_caminho_destino(temporario) as arquivo:
            yield arquivo
            arquivo.flush()
        if storage.existe(destino):
            storage.remover(destino)
        storage.mover(temporario, destino)
    except BaseException:
        _remover_temporario(storage, temporario)
        raise


def _remover_temporario(storage: StorageClient, temporario: str) -> None:
    try:
        if storage.existe(temporario):
            storage.remover(temporario)
    except OSError as erro:
        log.warning(f"[AVISO] Nao foi possivel remover temporario {temporario}: {erro}")


def copiar_remoto_para_smb(
    cliente_remoto: RemoteFileClient,
    origem_remota: str,
    storage: StorageClient,
    destino_smb: str,
) -> None:
    """Copia um arquivo remoto para o destino em blocos de 8 MB, de forma atomica."""
    with cliente_remoto.abrir_arquivo(origem_remota) as origem:
        with gravar_atomico(storage, destino_smb) as destino:
            shutil.copyfileobj(origem, destino, length=TAMANHO_BUFFER)


def mover_restantes_por_padrao(
    storage: StorageClient,
    destino_principal: str,
    pasta_destino: str,
    padroes: list[Pattern],
) -> None:
    """Move arquivos fora dos padroes para outra pasta do destino.

    Deixa na pasta principal so os arquivos do dia, que a carga vai importar.
    """
    if not storage.existe(pasta_destino):
        log.warning(f"A pasta de destino nao existe: {pasta_destino}")
        return

    for arquivo in storage.listar_arquivos(destino_principal):
        caminho_origem = montar_caminho_smb(destino_principal, arquivo)

        if storage.eh_pasta(caminho_origem):
            continue

        if any(padrao.match(arquivo) for padrao in padroes):
            log.info(f"Mantido: {arquivo}")
            continue

        caminho_destino = montar_caminho_smb(pasta_destino, arquivo)
        try:
            storage.mover(caminho_origem, caminho_destino)
            log.info(f"Movido: {arquivo} -> {pasta_destino}")
        except OSError as erro:
            log.error(f"Falha ao mover {arquivo}: {erro}")
