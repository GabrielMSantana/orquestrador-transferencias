"""Repositorio para salvar logs de execucao dos robos no SQL Server."""

import pyodbc

from src.domain.models.robo_log import RoboLog
from src.infrastructure.config.settings import obter_config_logs, obter_driver_odbc

COLUNAS_LOG = (
    "ID_EXECUCAO",
    "ROBO_NOME",
    "SCRIPT_NOME",
    "EVENTO_TIPO",
    "STATUS",
    "MENSAGEM",
    "ARQUIVOS",
    "CAMINHOS_ORIGEM",
    "CAMINHOS_DESTINO",
    "DETALHES_JSON",
    "DATA_INICIO",
    "DATA_FIM",
    "DURACAO_SEGUNDOS",
    "HOSTNAME",
    "USUARIO_WINDOWS",
    "PID",
)


def valores_do_log(log: RoboLog) -> tuple:
    """Devolve os valores do log na mesma ordem de COLUNAS_LOG."""
    return (
        str(log.id_execucao),
        log.robo_nome,
        log.script_nome,
        log.evento_tipo,
        log.status,
        log.mensagem,
        log.arquivos,
        log.caminhos_origem,
        log.caminhos_destino,
        log.detalhes_json,
        log.data_inicio,
        log.data_fim,
        log.duracao_segundos,
        log.hostname,
        log.usuario_windows,
        log.pid,
    )


def montar_filtro_transferidos(robo_nome: str | None) -> tuple[str, list]:
    """Monta o WHERE que busca transferencias com sucesso (mesmo SQL no SQL Server e SQLite)."""
    filtros = [
        "EVENTO_TIPO = ?",
        "STATUS = ?",
        "ARQUIVOS IS NOT NULL",
    ]
    parametros = ["TRANSFERENCIA", "SUCESSO"]

    if robo_nome:
        filtros.append("ROBO_NOME = ?")
        parametros.append(robo_nome)

    return " AND ".join(filtros), parametros


def separar_arquivos(linhas) -> set[str]:
    """Quebra a coluna ARQUIVOS ("a.csv; b.csv") em nomes minusculos."""
    arquivos = set()
    for row in linhas:
        for arquivo in str(row[0] or "").split(";"):
            nome = arquivo.strip()
            if nome:
                arquivos.add(nome.lower())
    return arquivos


class RobotLogsRepository:
    """Salva logs na base LOGS_ROBOS."""

    def __init__(self, config_db: dict | None = None):
        """Guarda a configuracao do banco de logs."""
        self.config_db = config_db or obter_config_logs()

    def salvar(self, log: RoboLog) -> None:
        """Insere um registro de log no banco."""
        query = f"""
            INSERT INTO dbo.ROBO_EXECUCAO_LOG ({", ".join(COLUNAS_LOG)})
            VALUES ({", ".join("?" for _ in COLUNAS_LOG)})
        """

        with self._conectar() as conexao:
            cursor = conexao.cursor()
            cursor.execute(query, *valores_do_log(log))
            conexao.commit()

    def listar_arquivos_transferidos(self, robo_nome: str | None = None) -> set[str]:
        """Lista nomes de arquivos ja registrados como transferencia com sucesso.

        Recebe:
            robo_nome: quando informado, filtra somente os logs desse robo.

        Retorna:
            Conjunto com nomes de arquivos em minusculo para comparacao exata.
        """
        where, parametros = montar_filtro_transferidos(robo_nome)
        query = f"""
            SELECT ARQUIVOS
            FROM dbo.ROBO_EXECUCAO_LOG
            WHERE {where}
        """

        with self._conectar() as conexao:
            cursor = conexao.cursor()
            cursor.execute(query, *parametros)
            return separar_arquivos(cursor.fetchall())

    def _conectar(self):
        """Abre conexao com o banco de logs."""
        return pyodbc.connect(
            f"DRIVER={{{obter_driver_odbc()}}};"
            f"SERVER={self.config_db['ipServidor']};"
            f"DATABASE={self.config_db['banco']};"
            f"UID={self.config_db['usuario']};"
            f"PWD={self.config_db['senha']};"
            "TrustServerCertificate=YES"
        )
