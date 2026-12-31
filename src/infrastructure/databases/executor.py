
import pyodbc

from src.infrastructure.config.settings import obter_driver_odbc
from src.shared.log_config import obter_logger

log = obter_logger(__name__)


class Conexao:
    def __init__(self, ipServidor: str, banco: str, usuario: str, senha: str):
        self.__ipServidor = ipServidor
        self.__banco = banco
        self.__usuario = usuario
        self.__senha = senha

    def obter_conexao(self) -> pyodbc.Connection:
        return pyodbc.connect(f"DRIVER={{{obter_driver_odbc()}}};"
                              f"SERVER={self.__ipServidor};"
                              f"DATABASE={self.__banco};"
                              f"UID={self.__usuario};"
                              f"PWD={self.__senha};"
                              "TrustServerCertificate=YES"
                              )


class Executor(Conexao):
    def __init__(self, ipServidor: str, banco: str, usuario: str, senha: str):
        super().__init__(ipServidor, banco, usuario, senha)

    def executar_query(self, *, query: str, parametros: list, fetch: str = None) -> list[dict] | dict | None:
        conexao = None
        try:
            conexao = self.obter_conexao()
            cursor = conexao.cursor()
            cursor.execute(query, parametros)

            if fetch == "one":
                colunas = [coluna[0] for coluna in cursor.description]
                dados = cursor.fetchone()
                return dict(zip(colunas, dados, strict=True)) if dados else None

            elif fetch == "all":
                colunas = [coluna[0] for coluna in cursor.description]
                return [dict(zip(colunas, dados, strict=True)) for dados in cursor.fetchall()]

            else:
                conexao.commit()

        except pyodbc.Error as e:
            log.error(f"Erro no banco: {e}")
            raise

        finally:
            if conexao is not None:
                conexao.close()
