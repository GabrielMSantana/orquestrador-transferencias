from typing import BinaryIO, Protocol


class StorageClient(Protocol):
    """
    Define o comportamento minimo de um destino de arquivos

    Implementacoes: SMBClient (producao, pastas de rede) e PastaLocalStorage
    (demo e testes, mapeia o caminho de rede para uma pasta do disco).
    Os caminhos seguem o padrao de rede do Windows (servidor, compartilhamento
    e pastas separados por barra invertida).
    """

    def listar_arquivos(self, caminho: str) -> list[str]:
        """
        lista arquivos existentes em uma pasta de destino

        Recebe:
            caminho: pasta onde os arquivos serao listados

        Retorna:
            lista com os nomes dos arquivos encontrados
        """

    def abrir_arquivo(self, caminho: str, modo: str = "rb") -> BinaryIO:
        """abre um arquivo do destino (rb, wb ou ab)"""

    def gerar_caminho_destino(self, caminho: str) -> BinaryIO:
        """
        abre um caminho de destino para gravacao

        Recebe:
            caminho: caminho completo onde o arquivo sera salvo

        Retorna:
            arquivo aberto para escrita
        """

    def existe(self, caminho: str) -> bool:
        """verifica se o arquivo ou pasta existe"""

    def eh_pasta(self, caminho: str) -> bool:
        """verifica se o caminho e uma pasta"""

    def remover(self, caminho: str) -> None:
        """remove um arquivo"""

    def mover(self, origem: str, destino: str) -> None:
        """move ou renomeia um arquivo"""

    def criar_pasta(self, caminho: str) -> None:
        """cria a pasta (e as pastas pai) se ainda nao existir"""
