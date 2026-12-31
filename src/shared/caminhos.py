"""Montagem de caminhos remotos (barra normal) e de rede (barra invertida).

Os jobs sempre falam em caminhos de producao: "/pasta/no/sftp" e
"\\\\servidor\\compartilhamento\\pasta". Quem traduz isso para disco local, na
demo e nos testes, e o PastaLocalStorage/PastaLocalRemoteClient.
"""

import posixpath


def montar_caminho_smb(pasta_destino: str, *partes: str) -> str:
    """Monta um caminho SMB usando barra invertida."""
    caminho = pasta_destino.rstrip("\\/")
    for parte in partes:
        caminho += "\\" + parte.strip("\\/")
    return caminho


def montar_caminho_remoto(pasta_origem: str, *partes: str) -> str:
    """Monta um caminho SFTP/FTP usando barra normal."""
    caminho = pasta_origem.rstrip("/")
    for parte in partes:
        caminho += "/" + parte.strip("/")
    return caminho or "/"


def pasta_do_caminho(caminho: str) -> str:
    """Retorna a pasta de um caminho SMB, FTP ou SFTP."""
    separador = "\\" if "\\" in caminho else "/"
    if separador not in caminho:
        return caminho
    return caminho.rsplit(separador, 1)[0]


def nome_arquivo_do_caminho(caminho: str) -> str:
    """Extrai o nome do arquivo de um caminho SMB, FTP ou SFTP."""
    return posixpath.basename(caminho.replace("\\", "/"))


def nome_seguro(nome_interno: str) -> str:
    """Devolve so o nome do arquivo de uma entrada de ZIP, sem pastas.

    Protege contra "zip slip": um ZIP com entrada "../../outra_pasta/x.txt"
    nao pode gravar fora da pasta de destino.

    Erro:
        ValueError se a entrada nao tiver nome de arquivo valido.
    """
    nome = nome_arquivo_do_caminho(nome_interno)
    if not nome or nome in {".", ".."}:
        raise ValueError(f"Nome de arquivo invalido dentro do ZIP: {nome_interno!r}")
    return nome
