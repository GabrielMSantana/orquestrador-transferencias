"""Configuracao do job principal do credor A."""

import re
from datetime import datetime

from src.domain.models.job_config import JobConfig
from src.infrastructure.config.env import obter_variavel
from src.jobs.cedentes import ID_CREDOR_A


def criar_job_credor_a() -> JobConfig:
    """Cria a configuracao do job principal do credor A.

    Retorna:
        Configuracao usada para buscar os ZIPs do dia (remessa, retirada e
        telefones bloqueados), extrair e converter os CSVs.
    """
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_a",
        id_cedente=ID_CREDOR_A,
        origem=obter_variavel("ORIGEM_CREDOR_A"),
        destino=obter_variavel("DESTINO_CREDOR_A"),
        extensao=".zip",
        padroes_nome=[
            re.compile(rf"^{data_hoje}_TELEFONES_BLOQUEADOS_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_RETIRADA_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_REMESSA_.*\.zip$", re.IGNORECASE),
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        usa_chave_privada=True,
        extrair_zip=True,
        converter_csv=True,
    )
