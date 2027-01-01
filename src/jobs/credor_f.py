"""Configuracao dos jobs do credor F."""

import re
from datetime import datetime

from src.domain.models.job_config import JobConfig
from src.infrastructure.config.env import obter_variavel
from src.jobs.cedentes import ID_CREDOR_F


def criar_job_credor_f() -> JobConfig:
    """Cria a configuracao do job do credor F.

    Retorna:
        Configuracao usada para buscar o CSV de pagamentos do dia.
    """
    data_hoje = datetime.now().strftime("%d%m%Y")

    return JobConfig(
        nome="credor_f",
        id_cedente=ID_CREDOR_F,
        origem=obter_variavel("ORIGEM_CREDOR_F"),
        destino=obter_variavel("DESTINO_CREDOR_F"),
        extensao=".csv",
        padroes_nome=[
            re.compile(rf"^Pagamento_Assessoria_{data_hoje}\.csv$", re.IGNORECASE)
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        converter_csv=True,
    )
