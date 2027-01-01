"""Adapters que trocam servidores reais por pastas do disco.

Usados na demo e nos testes. Os jobs continuam usando caminhos de producao
(/pasta/no/sftp e \\\\servidor\\compartilhamento\\pasta); aqui eles sao traduzidos
para <raiz>/... e qualquer caminho que tente sair da raiz e bloqueado.
"""

import os
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

from src.shared.filtros_arquivo import extensao_aceita, nome_corresponde, normalizar_extensoes
from src.shared.log_config import obter_logger

log = obter_logger(__name__)


class CaminhoForaDaRaizError(ValueError):
    """Tentativa de acessar um caminho fora da pasta permitida (path traversal)."""


class _PastaRaiz:
    """Traduz caminhos de producao para dentro de uma pasta raiz."""

    def __init__(self, raiz: str | os.PathLike):
        self.raiz = Path(raiz).resolve()
        self.raiz.mkdir(parents=True, exist_ok=True)

    def mapear(self, caminho: str) -> Path:
        """Converte o caminho para <raiz>/... e bloqueia path traversal.

        Exemplos:
            \\\\srv-arquivos\\automacao\\credor_a -> <raiz>/srv-arquivos/automacao/credor_a
            /saida/remessa/x.zip               -> <raiz>/saida/remessa/x.zip
            /saida/../../etc/passwd            -> CaminhoForaDaRaizError
        """
        relativo = str(caminho).replace("\\", "/").replace(":", "").lstrip("/")
        destino = (self.raiz / relativo).resolve()

        if destino != self.raiz and self.raiz not in destino.parents:
            raise CaminhoForaDaRaizError(f"Caminho fora da pasta permitida: {caminho}")

        return destino


class PastaLocalStorage(_PastaRaiz):
    """Implementa StorageClient (destino SMB) numa pasta local."""

    def listar_arquivos(self, caminho: str) -> list[str]:
        pasta = self.mapear(caminho)
        return sorted(item.name for item in pasta.iterdir() if item.is_file())

    def abrir_arquivo(self, caminho: str, modo: str = "rb"):
        return open(self.mapear(caminho), modo)

    def gerar_caminho_destino(self, caminho: str):
        return self.abrir_arquivo(caminho, "wb")

    def existe(self, caminho: str) -> bool:
        return self.mapear(caminho).exists()

    def eh_pasta(self, caminho: str) -> bool:
        return self.mapear(caminho).is_dir()

    def remover(self, caminho: str) -> None:
        self.mapear(caminho).unlink()

    def mover(self, origem: str, destino: str) -> None:
        os.rename(self.mapear(origem), self.mapear(destino))

    def criar_pasta(self, caminho: str) -> None:
        self.mapear(caminho).mkdir(parents=True, exist_ok=True)


class PastaLocalRemoteClient(_PastaRaiz):
    """Implementa a origem (SFTP ou FTP) de um credor numa pasta local."""

    def __init__(self, raiz: str | os.PathLike):
        super().__init__(raiz)
        self.fechado = False

    def _itens(self, caminho: str) -> list[os.DirEntry]:
        pasta = self.mapear(caminho)
        if not pasta.is_dir():
            log.warning(f"Diretorio remoto nao encontrado: {caminho}")
            return []
        return sorted((item for item in os.scandir(pasta) if item.is_file()), key=lambda item: item.name)

    def listar_arquivos(
        self,
        caminho: str,
        extensao_arquivo=None,
        nome_esperado=None,
        dia_referencia: str | None = None,
    ) -> list[str]:
        extensoes = normalizar_extensoes(extensao_arquivo)
        arquivos = []

        for item in self._itens(caminho):
            if not extensao_aceita(item.name, extensoes):
                continue
            if nome_esperado and not nome_corresponde(item.name, nome_esperado):
                continue
            if dia_referencia and _data_mtime(item.stat()).strftime("%Y%m%d") != dia_referencia:
                continue
            arquivos.append(item.name)

        return arquivos

    def listar_arquivos_mes(
        self,
        caminho: str,
        extensao_arquivo=None,
        mes_referencia: str | None = None,
        nome_esperado=None,
    ) -> list[str]:
        return [
            nome
            for nome in self.listar_arquivos(caminho, extensao_arquivo, nome_esperado)
            if not mes_referencia
            or _data_mtime(os.stat(self.mapear(f"{caminho}/{nome}"))).strftime("%Y%m").startswith(mes_referencia)
        ]

    def listar_arquivos_por_data_modificacao(
        self,
        caminho: str,
        extensao_arquivo=None,
        nome_esperado=None,
        data_referencia: date | None = None,
    ) -> list[dict]:
        data_base = data_referencia or date.today() - timedelta(days=2)
        arquivos = []

        for nome in self.listar_arquivos(caminho, extensao_arquivo, nome_esperado):
            info = os.stat(self.mapear(f"{caminho}/{nome}"))
            if _data_mtime(info) != data_base:
                continue
            arquivos.append(
                {
                    "nome": nome,
                    "tamanho": info.st_size,
                    "mtime": int(info.st_mtime),
                    "modificado_em": datetime.fromtimestamp(info.st_mtime),
                }
            )

        return arquivos

    def abrir_arquivo(self, caminho: str, modo: str = "rb"):
        return open(self.mapear(caminho), modo)

    def stat(self, caminho: str):
        return os.stat(self.mapear(caminho))

    def mover_arquivo(self, origem: str, destino: str) -> None:
        destino_local = self.mapear(destino)
        destino_local.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(self.mapear(origem), destino_local)

    def fechar(self) -> None:
        self.fechado = True

    def reconect(self) -> None:
        self.fechado = False


def _data_mtime(info) -> date:
    return date.fromtimestamp(info.st_mtime)
