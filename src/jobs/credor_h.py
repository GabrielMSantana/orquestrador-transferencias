"""Configuracao dos jobs do credor H."""

import re
from datetime import datetime

from src.domain.models.job_config import JobConfig
from src.infrastructure.config.env import obter_variavel
from src.jobs.cedentes import ID_CREDOR_H


def criar_job_credor_h() -> JobConfig:
    """Cria a configuracao do job principal do credor H.

    Retorna:
        Configuracao usada para buscar a lista de telefones bloqueados do dia.
    """
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_h",
        id_cedente=ID_CREDOR_H,
        origem=obter_variavel("ORIGEM_CREDOR_H"),
        destino=obter_variavel("DESTINO_CREDOR_H"),
        extensao=".csv",
        padroes_nome=[
            re.compile(rf"^base_blocklist_telefones_{data_hoje}\.csv$", re.IGNORECASE)
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        converter_csv=True,
    )


def criar_job_credor_h_complementar() -> JobConfig:
    """Cria a configuracao do job complementar do credor H.

    Depois da copia, tudo que nao for do dia sai da pasta principal e vai para
    a pasta ok, para a carga importar so os arquivos novos.
    """
    data_hoje = datetime.now().strftime("%Y%m%d")
    destino = obter_variavel("DESTINO_CREDOR_H_COMPLEMENTAR")

    return JobConfig(
        nome="credor_h_complementar",
        id_cedente=ID_CREDOR_H,
        origem=obter_variavel("ORIGEM_CREDOR_H"),
        destino=destino,
        extensao=".csv",
        padroes_nome=[
            re.compile(rf"^base_complementar_clientes_ep_assessoria_{data_hoje}\.csv$", re.IGNORECASE),
            re.compile(rf"^base_complementar_clientes_assessoria_{data_hoje}\.csv$", re.IGNORECASE),
            re.compile(rf"^base_complementar_clientes_email_ep_assessoria_{data_hoje}\.csv$", re.IGNORECASE),
            re.compile(rf"^base_complementar_clientes_email_assessoria_{data_hoje}\.csv$", re.IGNORECASE),
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        converter_csv=True,
        mover_restantes_para_ok=True,
        destino_ok=destino.rstrip("\\") + r"\ok",
    )
