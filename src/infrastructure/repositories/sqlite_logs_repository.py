"""Log de execucao em SQLite, com a mesma tabela e as mesmas regras do SQL Server.

Usado na demo (arquivo .db) e nos testes (":memory:").
"""

import sqlite3
import threading

from src.domain.models.robo_log import RoboLog
from src.infrastructure.repositories.robot_logs_repository import (
    COLUNAS_LOG,
    montar_filtro_transferidos,
    separar_arquivos,
    valores_do_log,
)

_CRIAR_TABELA = f"""
    CREATE TABLE IF NOT EXISTS ROBO_EXECUCAO_LOG (
        ID INTEGER PRIMARY KEY AUTOINCREMENT,
        {", ".join(f"{coluna} TEXT" for coluna in COLUNAS_LOG)}
    )
"""


class SQLiteLogsRepository:
    """Implementa RobotLogsRepositoryPort usando SQLite."""

    def __init__(self, caminho: str = ":memory:"):
        self._conexao = sqlite3.connect(caminho, check_same_thread=False)
        self._trava = threading.Lock()
        with self._trava:
            self._conexao.execute(_CRIAR_TABELA)
            self._conexao.commit()

    def salvar(self, log: RoboLog) -> None:
        query = f"""
            INSERT INTO ROBO_EXECUCAO_LOG ({", ".join(COLUNAS_LOG)})
            VALUES ({", ".join("?" for _ in COLUNAS_LOG)})
        """
        valores = tuple(
            valor.isoformat() if hasattr(valor, "isoformat") else valor
            for valor in valores_do_log(log)
        )
        with self._trava:
            self._conexao.execute(query, valores)
            self._conexao.commit()

    def listar_arquivos_transferidos(self, robo_nome: str | None = None) -> set[str]:
        where, parametros = montar_filtro_transferidos(robo_nome)
        with self._trava:
            linhas = self._conexao.execute(
                f"SELECT ARQUIVOS FROM ROBO_EXECUCAO_LOG WHERE {where}",
                parametros,
            ).fetchall()
        return separar_arquivos(linhas)

    def listar_eventos(self) -> list[dict]:
        """Devolve todos os eventos gravados (usado na demo e nos testes)."""
        with self._trava:
            cursor = self._conexao.execute(
                "SELECT ROBO_NOME, EVENTO_TIPO, STATUS, ARQUIVOS FROM ROBO_EXECUCAO_LOG ORDER BY ID"
            )
            colunas = [coluna[0] for coluna in cursor.description]
            return [dict(zip(colunas, linha, strict=True)) for linha in cursor.fetchall()]

    def fechar(self) -> None:
        self._conexao.close()
