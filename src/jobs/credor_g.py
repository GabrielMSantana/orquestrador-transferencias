"""Configuracao dos jobs do credor G."""

import re
from datetime import datetime

from src.domain.models.job_config import JobConfig
from src.infrastructure.config.env import obter_variavel
from src.jobs.cedentes import ID_CREDOR_G


def criar_job_credor_g() -> JobConfig:
    """Cria a configuracao do job do credor G.

    Retorna:
        Configuracao usada para buscar os ZIPs de parcelas e remessa do dia.
    """
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_g",
        id_cedente=ID_CREDOR_G,
        origem=obter_variavel("ORIGEM_CREDOR_G"),
        destino=obter_variavel("DESTINO_CREDOR_G"),
        extensao=".zip",
        padroes_nome=[
            re.compile(rf"^{data_hoje}_PARCELAS_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_REMESSA_.*\.zip$", re.IGNORECASE),
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        usa_chave_privada=True,
        extrair_zip=True,
        converter_csv=True,
    )
