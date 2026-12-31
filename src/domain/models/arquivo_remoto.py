from dataclasses import dataclass
from datetime import datetime


@dataclass
class ArquivoRemoto:
    """
    Guarda informacoes de um arquivo remoto

    Campos:
        nome: nome do arquivo
        caminho: caminho completo do arquivo na origem
        tamanho: tamanho do arquivo em bytes
        modificado_em: data de alteracao do arquivo
    """

    nome: str
    caminho: str
    tamanho: int | None = None
    modificado_em: datetime | None = None
