"""Configuracao dos jobs do credor C."""

import re
from datetime import datetime

from src.domain.models.job_config import JobConfig
from src.infrastructure.config.env import obter_variavel
from src.jobs.cedentes import ID_CREDOR_C


def criar_job_credor_c_carrinho() -> JobConfig:
    """Cria a configuracao do job de carrinho abandonado do credor C."""
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_c_carrinho",
        id_cedente=ID_CREDOR_C,
        origem=obter_variavel("ORIGEM_CREDOR_C_CARRINHO"),
        destino=obter_variavel("DESTINO_CREDOR_C_CARRINHO"),
        extensao=".zip",
        padroes_nome=[
            re.compile(rf"^TXT_CONSULTA_CARRINHO_{data_hoje}.*\.zip$", re.IGNORECASE)
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        extrair_zip=True,
        verificar_existencia_exata=True,
        verificar_por_prefixo=False,
    )


def criar_job_credor_c_ocorrencia() -> JobConfig:
    """Cria a configuracao do job de ocorrencias do credor C."""
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_c_ocorrencia",
        id_cedente=ID_CREDOR_C,
        origem=obter_variavel("ORIGEM_CREDOR_C_OCORRENCIA"),
        destino=obter_variavel("DESTINO_CREDOR_C_OCORRENCIA"),
        extensao=".zip",
        padroes_nome=[
            re.compile(rf"^TXT_CONSULTA_OCORRENCIA_{data_hoje}.*\.zip$", re.IGNORECASE)
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        extrair_zip=True,
        verificar_existencia_exata=True,
        verificar_por_prefixo=False,
    )


def criar_job_credor_c_remessa() -> JobConfig:
    """Cria a configuracao do job de remessa do credor C.

    O credor publica varias versoes da remessa ao longo do dia; so a mais
    recente do dia interessa.
    """
    return JobConfig(
        nome="credor_c_remessa",
        id_cedente=ID_CREDOR_C,
        origem=obter_variavel("ORIGEM_CREDOR_C_REMESSA"),
        destino=obter_variavel("DESTINO_CREDOR_C_REMESSA"),
        extensao=".zip",
        padroes_nome=[],
        servidor_destino="automacao",
        tipo_origem="sftp",
        extrair_zip=True,
        selecionar_mais_recente_do_dia=True,
        verificar_existencia_exata=True,
        verificar_por_prefixo=False,
    )
