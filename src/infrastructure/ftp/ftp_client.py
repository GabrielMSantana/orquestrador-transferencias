"""Cliente FTP usado para listar, abrir, enviar e mover arquivos."""

import os
from datetime import datetime
from ftplib import FTP, all_errors, error_perm
from io import BytesIO
from time import sleep

from src.shared.filtros_arquivo import extensao_aceita, nome_corresponde, normalizar_extensoes
from src.shared.log_config import obter_logger

log = obter_logger(__name__)


class FTPClient:
    """Representa uma conexao FTP."""

    def __init__(
        self,
        hostname: str,
        user: str,
        password: str,
        port: int = 21,
        passive: bool = True,
    ):
        """Cria o cliente FTP e conecta no servidor."""
        self.hostname = hostname
        self.user = user
        self.password = password
        self.port = port
        self.passive = passive
        self._ftp = None
        self._connect()

    def _connect(self) -> None:
        """Tenta conectar no FTP algumas vezes."""
        for tentativa in range(5):
            try:
                ftp = FTP()
                ftp.connect(self.hostname, self.port, timeout=15)
                ftp.login(self.user, self.password)
                ftp.set_pasv(self.passive)
                self._ftp = ftp
                return
            except all_errors as erro:
                log.warning(f"Falha FTP tentativa {tentativa + 1}/5: {erro}")
                sleep(3)

        raise ConnectionError("Nao foi possivel conectar ao FTP.")

    def listar_arquivos(
        self,
        caminho: str,
        extensao_arquivo: str | tuple[str, ...] | None = None,
        nome_esperado=None,
        dia_referencia: str | None = None,
    ) -> list[str]:
        """Lista arquivos do FTP filtrando por extensao, nome e data."""
        try:
            self._ftp.cwd(caminho)
            arquivos = self._ftp.nlst()
        except error_perm as erro:
            log.warning(f"Diretorio remoto nao encontrado: {caminho} ({erro})")
            return []
        except all_errors as erro:
            log.error(f"Erro ao listar arquivos FTP: {erro}")
            return []

        extensoes = normalizar_extensoes(extensao_arquivo)
        arquivos_filtrados = []

        for arquivo in arquivos:
            nome = os.path.basename(arquivo)

            if not extensao_aceita(nome, extensoes):
                continue

            if nome_esperado and not nome_corresponde(nome, nome_esperado):
                continue

            if dia_referencia and self._data_modificacao(nome) != dia_referencia:
                continue

            arquivos_filtrados.append(nome)

        return arquivos_filtrados

    def listar_arquivos_mes(
        self,
        caminho: str,
        extensao_arquivo: str | tuple[str, ...] | None = None,
        mes_referencia: str | None = None,
        nome_esperado=None,
    ) -> list[str]:
        """Lista arquivos do FTP filtrando pelo mes de modificacao."""
        try:
            self._ftp.cwd(caminho)
            arquivos = self._ftp.nlst()
        except error_perm as erro:
            log.warning(f"Diretorio remoto nao encontrado: {caminho} ({erro})")
            return []

        extensoes = normalizar_extensoes(extensao_arquivo)
        arquivos_filtrados = []

        for arquivo in arquivos:
            nome = os.path.basename(arquivo)

            if not extensao_aceita(nome, extensoes):
                continue

            data_modificacao = self._data_modificacao(nome)
            if mes_referencia and not data_modificacao.startswith(mes_referencia):
                continue

            if nome_esperado and not nome_corresponde(nome, nome_esperado):
                continue

            arquivos_filtrados.append(nome)

        return arquivos_filtrados

    def abrir_arquivo(self, caminho: str, modo: str = "rb") -> BytesIO:
        """Abre um arquivo FTP e devolve o conteudo em memoria."""
        buffer = BytesIO()
        self._ftp.retrbinary(f"RETR {caminho}", buffer.write)
        buffer.seek(0)
        return buffer

    def stat(self, caminho: str):
        """Busca tamanho e data de modificacao (SIZE e MDTM)."""
        tamanho = self._ftp.size(caminho)
        resposta = self._ftp.sendcmd(f"MDTM {caminho}")
        data = datetime.strptime(resposta[4:].split(".")[0], "%Y%m%d%H%M%S")
        return os.stat_result((0, 0, 0, 0, 0, 0, tamanho or 0, 0, int(data.timestamp()), 0))

    def mover_arquivo(self, origem: str, destino: str) -> None:
        """Move um arquivo dentro do FTP."""
        self._ftp.rename(origem, destino)

    def fechar(self) -> None:
        """Fecha a conexao FTP."""
        if self._ftp:
            self._ftp.quit()

    def _data_modificacao(self, nome_arquivo: str) -> str:
        """Busca a data de modificacao de um arquivo no FTP."""
        try:
            resposta = self._ftp.sendcmd(f"MDTM {nome_arquivo}")
            data_str = resposta[4:].split(".")[0]
            return datetime.strptime(data_str, "%Y%m%d%H%M%S").strftime("%Y%m%d")
        except (all_errors + (ValueError,)):
            return ""
