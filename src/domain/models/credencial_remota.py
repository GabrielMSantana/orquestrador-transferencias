from dataclasses import dataclass


@dataclass
class CredencialRemota:
    """
    Guarda os dados de conexao de um cliente

    Campos:
        hostname: endereco do servidor FTP ou SFTP
        usuario: usuario usado na conexao
        senha: senha, chave ou caminho da chave usada na conexao
        porta: porta usada na conexao
        nome_cedente: nome do cliente ou carteira, quando existir
        origem_carga: pasta de orgime cadastrada no banco, quando existir
        destino_carga: pasta de destino cadastrada no banco
    """

    hostname: str
    usuario: str
    senha: str
    porta: int
    nome_cedente: str | None = None
    origem_carga: str | None = None
    destino_carga: str | None = None
