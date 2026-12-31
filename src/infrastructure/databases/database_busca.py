from src.infrastructure.config.env import obter_variavel

from .executor import Executor

TABELA_CONEXOES_PADRAO = "[transferencia].[TB_CONEXAO_REMOTA]"


class Busca_Arquivos:
    def __init__(self, conexao: dict):
        self.executor = Executor(**conexao)
        self.tabela = obter_variavel("DB_TABELA_CONEXOES", obrigatoria=False, padrao=TABELA_CONEXOES_PADRAO)

    def obter_credencial(self, id_cedente: int) -> dict | None:
        query = f"""
                    SELECT
                        NM_CEDENTE,
                        HOSTNAME,
                        USUARIO,
                        SENHA,
                        PORTA_HOST,
                        ORIGEM_CARGA,
                        DESTINO_CARGA
                    FROM {self.tabela} WITH(NOLOCK)
                    WHERE ID_CEDENTE = ?
                """
        parametros = [id_cedente]

        return self.executor.executar_query(query=query, parametros=parametros, fetch="one")
