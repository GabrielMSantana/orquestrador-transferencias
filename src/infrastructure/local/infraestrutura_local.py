"""Infraestrutura local: tudo em pastas do disco e SQLite (demo e testes)."""

from pathlib import Path

from src.domain.models.credencial_remota import CredencialRemota
from src.infrastructure.local.pasta_local import PastaLocalRemoteClient, PastaLocalStorage
from src.infrastructure.notificacoes.notificadores import NotificadorConsole
from src.infrastructure.repositories.credentials_repository import MemoriaCredentialsRepository
from src.infrastructure.repositories.sqlite_logs_repository import SQLiteLogsRepository


class InfraestruturaLocal:
    """Implementa Infraestrutura sem rede e sem banco.

    Estrutura no disco:
        <raiz>/credores/<hostname do credor>/...   -> servidores SFTP/FTP dos credores
        <raiz>/rede/<servidor>/<compartilhamento>/  -> pastas de rede (SMB)
    """

    def __init__(
        self,
        raiz: str | Path,
        credenciais: dict[int, CredencialRemota],
        logs: SQLiteLogsRepository | None = None,
    ):
        self.raiz = Path(raiz)
        self.raiz_credores = self.raiz / "credores"
        self.raiz_rede = self.raiz / "rede"
        self._credenciais = MemoriaCredentialsRepository(credenciais)
        self.logs = logs or SQLiteLogsRepository()
        self.notificador_telegram = NotificadorConsole("Telegram")
        self.notificador_email = NotificadorConsole("E-mail")
        self.clientes_abertos: list[PastaLocalRemoteClient] = []

    def obter_credencial(self, id_cedente: int, banco: str | None = None) -> CredencialRemota:
        return self._credenciais.obter_credencial(id_cedente)

    def criar_cliente_remoto(
        self,
        tipo_origem: str,
        credencial: CredencialRemota,
        usa_chave_privada: bool | None = False,
    ) -> PastaLocalRemoteClient:
        if tipo_origem not in {"sftp", "ftp"}:
            raise ValueError(f"Tipo de origem nao suportado: {tipo_origem}")
        cliente = PastaLocalRemoteClient(self.raiz_credores / credencial.hostname)
        self.clientes_abertos.append(cliente)
        return cliente

    def criar_storage(self, servidor: str) -> PastaLocalStorage:
        return PastaLocalStorage(self.raiz_rede)

    def pasta_credor(self, hostname: str) -> Path:
        """Pasta local que faz o papel do servidor do credor."""
        return self.raiz_credores / hostname

    def pasta_rede(self, caminho_unc: str) -> Path:
        """Pasta local que faz o papel de um caminho de rede."""
        return PastaLocalStorage(self.raiz_rede).mapear(caminho_unc)
