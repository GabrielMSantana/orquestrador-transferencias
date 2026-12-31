"""Funcoes para trabalhar com arquivos ZIP no destino."""

import zipfile

from src.domain.interfaces.storage_client import StorageClient
from src.shared.caminhos import montar_caminho_smb, nome_seguro
from src.shared.log_config import obter_logger

log = obter_logger(__name__)


def extrair_zip_smb(storage: StorageClient, caminho_zip: str, pasta_destino: str) -> list[str]:
    """Extrai um ZIP que esta no destino.

    Pastas internas do ZIP sao ignoradas e so o nome do arquivo e usado, entao
    uma entrada como "../../outra_pasta/x.txt" vira "x.txt" dentro da pasta de
    destino (protecao contra zip slip).

    Recebe:
        storage: destino onde o ZIP esta.
        caminho_zip: caminho completo do arquivo ZIP.
        pasta_destino: pasta onde os arquivos serao extraidos.

    Retorna:
        Lista com os caminhos completos dos arquivos extraidos.
    """
    arquivos_extraidos = []

    with storage.abrir_arquivo(caminho_zip, "rb") as zip_data:
        with zipfile.ZipFile(zip_data) as zip_ref:
            for nome_interno in zip_ref.namelist():
                if nome_interno.endswith("/"):
                    continue

                nome_arquivo = nome_seguro(nome_interno)
                destino_extraido = montar_caminho_smb(pasta_destino, nome_arquivo)

                with storage.abrir_arquivo(destino_extraido, "wb") as arquivo_destino:
                    arquivo_destino.write(zip_ref.read(nome_interno))

                arquivos_extraidos.append(destino_extraido)
                log.info(f"Extraido: {nome_arquivo}")

    return arquivos_extraidos


def remover_arquivo_smb(storage: StorageClient, caminho_arquivo: str) -> None:
    """Remove um arquivo do destino se ele existir.

    Recebe:
        storage: destino onde o arquivo esta.
        caminho_arquivo: caminho completo do arquivo.
    """
    if storage.existe(caminho_arquivo):
        storage.remover(caminho_arquivo)
