from datetime import date
from typing import Any, BinaryIO, Protocol


class RemoteFileClient(Protocol):
    """
    Define o comportamento minimo de uma origem de arquivos

    Implementacoes: SFTPClient, FTPClient (producao) e PastaLocalRemoteClient
    (demo e testes, usa uma pasta do disco como se fosse o servidor do credor).
    """

    def listar_arquivos(self, caminho: str, extensao_arquivo=None, nome_esperado=None) -> list[str]:
        """
        Lista arquivos disponiveis em uma pasta remota

        Recebe:
            caminho: pasta onde os arquivos serao procurados
            extensao_arquivo: extensao esperada dos arquivos
            nome_esperado: nome ou padrao esperado para filtrar arquivos

        Retorna:
            Lista com os nome dos arquivos encontrados
        """

    def abrir_arquivo(self, caminho: str, modo: str = "rb") -> BinaryIO:
        """
        abre um arquivo remoto para leitura ou escrita

        Recebe:
            caminho: caminho completo do arquivo remoto
            modo: modo de abertura, por exemplo "rb" para leitura em bytes

        Retorna:
            arquivo aberto
        """

    def stat(self, caminho: str) -> Any:
        """
        busca informacoes do arquivo remoto

        Retorna:
            objeto com pelo menos st_size e st_mtime
        """

    def fechar(self) -> None:
        """fecha a conexao com a origem"""


class FtpFileClient(RemoteFileClient, Protocol):
    """Origem FTP: alem do basico, filtra por data e move arquivos ja lidos."""

    def listar_arquivos(
        self,
        caminho: str,
        extensao_arquivo=None,
        nome_esperado=None,
        dia_referencia: str | None = None,
    ) -> list[str]:
        """Lista arquivos, opcionalmente so os modificados no dia AAAAMMDD."""

    def listar_arquivos_mes(
        self,
        caminho: str,
        extensao_arquivo=None,
        mes_referencia: str | None = None,
        nome_esperado=None,
    ) -> list[str]:
        """Lista arquivos modificados no mes AAAAMM."""

    def mover_arquivo(self, origem: str, destino: str) -> None:
        """Move o arquivo dentro do proprio servidor (ex.: para uma pasta de lidos)."""


class SftpFileClient(RemoteFileClient, Protocol):
    """Origem SFTP: alem do basico, filtra por data e reconecta em queda."""

    def listar_arquivos_por_data_modificacao(
        self,
        caminho: str,
        extensao_arquivo=None,
        nome_esperado=None,
        data_referencia: date | None = None,
    ) -> list[dict]:
        """Lista arquivos modificados numa data, com nome, tamanho e mtime."""

    def reconect(self) -> None:
        """Fecha e abre de novo a conexao."""
