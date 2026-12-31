from typing import Protocol

from src.domain.interfaces.notificador import Notificador
from src.domain.interfaces.remote_file_client import RemoteFileClient
from src.domain.interfaces.robot_logs_repository import RobotLogsRepositoryPort
from src.domain.interfaces.storage_client import StorageClient
from src.domain.models.credencial_remota import CredencialRemota


class Infraestrutura(Protocol):
    """
    Fabrica de tudo que um job precisa para rodar

    Os jobs pedem "um cliente SFTP para o credor X" ou "o servidor de destino
    automacao" sem saber se do outro lado ha um servidor real ou uma pasta local.

    Implementacoes:
        InfraestruturaProducao: banco de credenciais, SFTP/FTP, SMB e SQL Server
        InfraestruturaLocal: tudo em pastas locais e SQLite (demo e testes)
    """

    logs: RobotLogsRepositoryPort
    notificador_telegram: Notificador
    notificador_email: Notificador

    def obter_credencial(self, id_cedente: int, banco: str | None = None) -> CredencialRemota:
        """busca host, usuario, senha e pastas do credor"""

    def criar_cliente_remoto(
        self,
        tipo_origem: str,
        credencial: CredencialRemota,
        usa_chave_privada: bool = False,
    ) -> RemoteFileClient:
        """abre a conexao com a origem: 'sftp' ou 'ftp'"""

    def criar_storage(self, servidor: str) -> StorageClient:
        """abre a conexao com um servidor de destino: 'carga', 'automacao' ou 'relatorios'"""
