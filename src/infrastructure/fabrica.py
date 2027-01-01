"""Infraestrutura de producao: banco de credenciais, SFTP/FTP, SMB e SQL Server."""

import os

from src.domain.models.credencial_remota import CredencialRemota
from src.infrastructure.config.env import obter_variavel
from src.infrastructure.config.settings import obter_config_banco, obter_config_servidor
from src.infrastructure.notificacoes.notificadores import EmailNotificador, TelegramNotificador


def _lista_env(nome: str) -> list[str]:
    """Le uma lista separada por virgula do .env."""
    valor = obter_variavel(nome, obrigatoria=False) or ""
    return [item.strip() for item in valor.split(",") if item.strip()]


def resolver_chave_privada(valor: str | None, obrigatoria: bool = True) -> str | None:
    """Resolve o arquivo da chave privada SFTP.

    O campo SENHA da tabela de conexoes guarda o nome do arquivo .pem quando o
    credor usa chave. O arquivo fica em DIRETORIO_CHAVES (padrao: ./senhas),
    que nunca vai para o git.

    Recebe:
        valor: caminho absoluto ou nome do arquivo da chave.
        obrigatoria: True devolve o caminho mesmo sem o arquivo existir (o
            paramiko acusa o erro); False devolve None se nao achar, e a
            conexao segue por senha.
    """
    if not valor:
        return None

    if os.path.isabs(valor) and os.path.exists(valor):
        return valor

    pasta_chaves = obter_variavel("DIRETORIO_CHAVES", obrigatoria=False) or os.path.join(os.getcwd(), "senhas")
    caminho = os.path.join(pasta_chaves, valor)

    if obrigatoria or os.path.exists(caminho):
        return caminho

    return None


class InfraestruturaProducao:
    """Implementa Infraestrutura com os servidores reais.

    As conexoes so sao abertas quando o job pede, e as bibliotecas de rede so
    sao importadas aqui, para que a demo e os testes rodem sem elas.
    """

    def __init__(self):
        self._logs = None
        self.notificador_telegram = TelegramNotificador(
            obter_variavel("TELEGRAM_TOKEN", obrigatoria=False),
            obter_variavel("TELEGRAM_CHAT_ID", obrigatoria=False),
        )
        self.notificador_email = EmailNotificador(
            remetente=obter_variavel("EMAIL_REMETENTE", obrigatoria=False),
            senha=obter_variavel("EMAIL_SENHA", obrigatoria=False),
            destinatarios=_lista_env("EMAIL_DESTINATARIOS"),
            copia=_lista_env("EMAIL_COPIA"),
            host=obter_variavel("SMTP_HOST", obrigatoria=False, padrao="smtp.example.com"),
            porta=int(obter_variavel("SMTP_PORTA", obrigatoria=False, padrao="465")),
        )

    @property
    def logs(self):
        if self._logs is None:
            from src.infrastructure.repositories.robot_logs_repository import RobotLogsRepository

            self._logs = RobotLogsRepository()
        return self._logs

    def obter_credencial(self, id_cedente: int, banco: str | None = None) -> CredencialRemota:
        from src.infrastructure.repositories.credentials_repository import DatabaseCredentialsRepository

        return DatabaseCredentialsRepository(obter_config_banco(banco)).obter_credencial(id_cedente)

    def criar_cliente_remoto(
        self,
        tipo_origem: str,
        credencial: CredencialRemota,
        usa_chave_privada: bool | None = False,
    ):
        """Cria FTP ou SFTP.

        usa_chave_privada:
            True  -> SENHA e o nome do arquivo da chave
            False -> SENHA e a senha
            None  -> detecta: usa chave se o arquivo existir, senao senha
        """
        if tipo_origem == "sftp":
            from src.infrastructure.sftp.sftp_client import SFTPClient

            if usa_chave_privada is None:
                key_file = resolver_chave_privada(credencial.senha, obrigatoria=False)
            elif usa_chave_privada:
                key_file = resolver_chave_privada(credencial.senha)
            else:
                key_file = None

            return SFTPClient(
                hostname=credencial.hostname,
                user=credencial.usuario,
                password=None if key_file else credencial.senha,
                port=credencial.porta,
                key_file=key_file,
                known_hosts=obter_variavel("SFTP_KNOWN_HOSTS", obrigatoria=False) or None,
            )

        if tipo_origem == "ftp":
            from src.infrastructure.ftp.ftp_client import FTPClient

            return FTPClient(
                hostname=credencial.hostname,
                user=credencial.usuario,
                password=credencial.senha,
                port=credencial.porta or 21,
            )

        raise ValueError(f"Tipo de origem nao suportado: {tipo_origem}")

    def criar_storage(self, servidor: str):
        """Cria e conecta o cliente SMB de destino."""
        from src.infrastructure.smb.smb_client import SMBClient

        config_sv = obter_config_servidor(servidor)
        smb = SMBClient(config_sv["ipServidor"], config_sv["usuario"], config_sv["senha"])
        smb.conectar()
        return smb
