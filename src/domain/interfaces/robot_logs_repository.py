from typing import Protocol

from src.domain.models.robo_log import RoboLog


class RobotLogsRepositoryPort(Protocol):
    """
    Define onde ficam os logs de execucao dos robos

    O log tem dois papeis: auditoria (o que foi transferido, quando, por quem)
    e idempotencia (um arquivo registrado como transferido nao e copiado de novo,
    mesmo que alguem mova ou apague o arquivo do destino).

    Implementacoes: RobotLogsRepository (SQL Server) e SQLiteLogsRepository
    (demo e testes).
    """

    def salvar(self, log: RoboLog) -> None:
        """grava um evento de execucao"""

    def listar_arquivos_transferidos(self, robo_nome: str | None = None) -> set[str]:
        """devolve os nomes (em minusculo) ja transferidos com sucesso"""
