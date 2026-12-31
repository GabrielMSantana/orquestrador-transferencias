from src.infrastructure.config.env import obter_variavel

# Servidores de destino (pastas de rede). Cada um tem host, usuario e senha no .env:
#   SMB_CARGA_HOST / SMB_CARGA_USUARIO / SMB_CARGA_SENHA ...
SERVIDORES_SMB = ("carga", "automacao", "relatorios")


def obter_config_banco(banco: str | None = None) -> dict:
    """
    monta a configuracao do banco onde ficam as credenciais dos credores

    Recebe:
        banco: nome do banco que sera usado (padrao: DB_NAME do .env)

    Retorna:
        dicionario com servidor, banco, usuario e senha
    """

    return {
        "ipServidor": obter_variavel("DB_SERVER"),
        "banco": banco or obter_variavel("DB_NAME"),
        "usuario": obter_variavel("DB_USER"),
        "senha": obter_variavel("DB_PASSWORD"),
    }


def obter_config_logs() -> dict:
    """
    monta a configuracao do banco de logs dos robos

    Retorna:
        dicionario com servidor, banco, usuario e senha
    """

    return {
        "ipServidor": _obter_variavel_com_fallback("LOG_DB_SERVER", lambda: obter_variavel("DB_SERVER")),
        "banco": _obter_variavel_com_fallback("LOG_DB_NAME", lambda: "LOGS_ROBOS"),
        "usuario": _obter_variavel_com_fallback("LOG_DB_USER", lambda: obter_variavel("DB_USER")),
        "senha": _obter_variavel_com_fallback("LOG_DB_PASSWORD", lambda: obter_variavel("DB_PASSWORD")),
    }


def obter_driver_odbc() -> str:
    """Driver ODBC usado nas conexoes com o SQL Server."""
    return obter_variavel("DB_DRIVER", obrigatoria=False, padrao="SQL Server")


def _obter_variavel_com_fallback(nome: str, fallback) -> str:
    """
    busca uma variavel e usa fallback quando ela nao existe ou esta vazia

    Recebe:
        nome: nome da variavel no .env
        fallback: funcao que devolve o valor usado quando a variavel estiver vazia
            (so e chamada se precisar, para nao exigir variaveis sem necessidade)

    Retorna:
        valor final para uso na configuracao
    """
    valor = obter_variavel(nome, obrigatoria=False)
    return valor.strip() if valor and valor.strip() else fallback()


def modo_teste_ativo() -> bool:
    """
    verifica se o modo de teste esta ativo

    Retorna:
        True quando MODO_TESTE estiver como true, 1, sim ou yes
    """
    valor = obter_variavel("MODO_TESTE", obrigatoria=False, padrao="false")
    return str(valor).strip().lower() in {"true", "1", "sim", "s", "yes"}


def obter_diretorio_teste_saida() -> str | None:
    """
    busca o diretorio usado para saida em modo de teste

    Retorna:
        caminho de teste quando estiver configurado
    """
    return obter_variavel("DIRETORIO_TESTE_SAIDA", obrigatoria=False)


def resolver_destino_execucao(destino_real: str, robo_nome: str | None = None) -> str:
    """
    resolve o destino final considerando o modo de teste

    Recebe:
        destino_real: caminho original de producao
        robo_nome: nome do robo. Mantido apenas para compatibilidade.

    Retorna:
        destino real em producao ou exatamente o destino de teste quando MODO_TESTE=true
    """
    if not modo_teste_ativo():
        return destino_real

    destino_teste = obter_diretorio_teste_saida()
    if not destino_teste:
        raise ValueError("MODO_TESTE=true, mas DIRETORIO_TESTE_SAIDA nao foi configurado.")

    return destino_teste


def obter_config_servidor(nome_servidor: str) -> dict:
    """
    monta a configuracao de um servidor SMB pelo nome

    Recebe:
        nome_servidor: "carga", "automacao" ou "relatorios"

    Retorna:
        dicionario com servidor, usuario e senha
    """
    if nome_servidor not in SERVIDORES_SMB:
        raise ValueError(f"Servidor SMB nao configurado: {nome_servidor}")

    prefixo = f"SMB_{nome_servidor.upper()}"
    return {
        "ipServidor": obter_variavel(f"{prefixo}_HOST"),
        "usuario": obter_variavel(f"{prefixo}_USUARIO"),
        "senha": obter_variavel(f"{prefixo}_SENHA"),
    }
