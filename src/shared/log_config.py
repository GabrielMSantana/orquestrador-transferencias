"""Configuracao de log do projeto.

Cada job agendado roda num processo separado, entao cada um grava no seu
arquivo (logs/<job>.log), com rotacao diaria e 7 dias de historico. Sem nome de
arquivo (demo e testes), loga so no terminal.
"""

import logging
import os
from logging.handlers import TimedRotatingFileHandler

NOME_LOGGER = "orquestrador"
_QTD_BACKUPS = 6


def obter_logger(nome_modulo: str) -> logging.Logger:
    """Devolve o logger de um modulo. Use no topo do arquivo:
    log = obter_logger(__name__)
    """
    return logging.getLogger(f"{NOME_LOGGER}.{nome_modulo}")


def _raiz_projeto() -> str:
    atual = os.path.abspath(__file__)
    for _ in range(3):
        atual = os.path.dirname(atual)
    return atual


def configurar_log(nome_arquivo: str | None = None, nivel: int = logging.INFO) -> logging.Logger:
    """Configura o logger raiz do projeto uma unica vez."""
    logger = logging.getLogger(NOME_LOGGER)

    if getattr(logger, "_configurado", False):
        return logger

    logger.setLevel(nivel)
    logger.propagate = False
    formato = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    if nome_arquivo:
        dir_logs = os.getenv("LOG_DIR") or os.path.join(_raiz_projeto(), "logs")
        os.makedirs(dir_logs, exist_ok=True)
        arquivo = TimedRotatingFileHandler(
            os.path.join(dir_logs, nome_arquivo),
            when="midnight",
            backupCount=_QTD_BACKUPS,
            encoding="utf-8",
        )
        arquivo.suffix = "%Y-%m-%d"
        arquivo.setFormatter(formato)
        logger.addHandler(arquivo)

    console = logging.StreamHandler()
    console.setFormatter(formato)
    logger.addHandler(console)

    logger._configurado = True
    return logger
