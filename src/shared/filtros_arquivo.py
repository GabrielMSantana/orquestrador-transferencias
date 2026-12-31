"""Filtros de nome e extensao usados por todas as origens (SFTP, FTP e pasta local).

Antes cada cliente tinha a sua copia destas funcoes. Agora ficam num lugar so,
para que SFTP, FTP e o cliente falso da demo filtrem exatamente igual.
"""

import re


def normalizar_extensoes(extensao_arquivo) -> tuple[str, ...]:
    """Transforma extensoes em uma tupla padronizada em minusculo.

    Recebe:
        extensao_arquivo: None, ".csv" ou (".csv", ".txt").
    """
    if not extensao_arquivo:
        return tuple()
    if isinstance(extensao_arquivo, str):
        return (extensao_arquivo.lower(),)
    return tuple(ext.lower() for ext in extensao_arquivo if isinstance(ext, str) and ext)


def extensao_aceita(nome_arquivo: str, extensoes: tuple[str, ...]) -> bool:
    """Verifica se o arquivo termina com uma das extensoes (sem extensao = aceita tudo)."""
    return not extensoes or nome_arquivo.lower().endswith(extensoes)


def nome_corresponde(nome_arquivo: str, nome_esperado) -> bool:
    """Verifica se o nome combina com string, regex ou lista de regex.

    - string: nome exato
    - regex: padrao.match
    - lista: basta um padrao combinar (lista vazia aceita tudo)
    - None: aceita tudo
    """
    if nome_esperado is None:
        return True
    if isinstance(nome_esperado, re.Pattern):
        return bool(nome_esperado.match(nome_arquivo))
    if isinstance(nome_esperado, list):
        if not nome_esperado:
            return True
        return any(nome_corresponde(nome_arquivo, padrao) for padrao in nome_esperado)
    if isinstance(nome_esperado, str):
        return nome_arquivo == nome_esperado
    return True
