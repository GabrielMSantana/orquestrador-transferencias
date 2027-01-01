"""Configuracao dos jobs derivados do credor A (outras carteiras do mesmo credor)."""

import re
from datetime import datetime

from src.domain.models.job_config import JobConfig
from src.infrastructure.config.env import obter_variavel
from src.jobs.cedentes import ID_CREDOR_A, ID_CREDOR_A_PARCEIRO


def criar_job_credor_a_parceiro() -> JobConfig:
    """Cria a configuracao do job da carteira parceira do credor A."""
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_a_parceiro",
        id_cedente=ID_CREDOR_A_PARCEIRO,
        origem=obter_variavel("ORIGEM_CREDOR_A_PARCEIRO"),
        destino=obter_variavel("DESTINO_CREDOR_A_PARCEIRO"),
        extensao=".zip",
        padroes_nome=[
            re.compile(rf"^{data_hoje}_TELEFONE_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_TELEFONES_BLOQUEADOS_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_RETIRADA_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_REMESSA_PARCEIRO_.*\.zip$", re.IGNORECASE),
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        usa_chave_privada=True,
        extrair_zip=True,
        converter_csv=True,
    )


def criar_job_credor_a_digital() -> JobConfig:
    """Cria a configuracao do job da carteira digital do credor A."""
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_a_digital",
        id_cedente=ID_CREDOR_A,
        origem=obter_variavel("ORIGEM_CREDOR_A_DIGITAL"),
        destino=obter_variavel("DESTINO_CREDOR_A_DIGITAL"),
        extensao=".zip",
        padroes_nome=[
            re.compile(rf"^{data_hoje}_TELEFONE_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_TELEFONES_BLOQUEADOS_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_RETIRADA_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_REMESSA_PARCEIRO_.*\.zip$", re.IGNORECASE),
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        usa_chave_privada=True,
        extrair_zip=True,
        converter_csv=True,
    )


def criar_job_credor_a_especial() -> JobConfig:
    """Cria a configuracao do job da carteira especial do credor A."""
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_a_especial",
        id_cedente=ID_CREDOR_A,
        origem=obter_variavel("ORIGEM_CREDOR_A_ESPECIAL"),
        destino=obter_variavel("DESTINO_CREDOR_A_ESPECIAL"),
        extensao=".zip",
        padroes_nome=[
            re.compile(rf"^{data_hoje}_RETIRADA_0001_OUT.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_REMESSA_PARCEIRO_0001_OUT.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_TELEFONE_0001_OUT.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_TELEFONE_BLOQUEADO_0001_OUT.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_TELEFONES_BLOQUEADOS_0001_OUT.*\.zip$", re.IGNORECASE),
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        usa_chave_privada=True,
        extrair_zip=True,
        converter_csv=True,
    )


def criar_job_credor_a_recuperacao() -> JobConfig:
    """Cria a configuracao do job da carteira de recuperacao do credor A."""
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_a_recuperacao",
        id_cedente=ID_CREDOR_A,
        origem=obter_variavel("ORIGEM_CREDOR_A_RECUPERACAO"),
        destino=obter_variavel("DESTINO_CREDOR_A_RECUPERACAO"),
        extensao=".zip",
        padroes_nome=[
            re.compile(rf"^{data_hoje}_TELEFONES_BLOQUEADOS_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_RETIRADA_.*\.zip$", re.IGNORECASE),
            re.compile(rf"^{data_hoje}_REMESSA_PARCEIRO_.*\.zip$", re.IGNORECASE),
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        usa_chave_privada=True,
        extrair_zip=True,
        converter_csv=True,
    )


def criar_job_credor_a_recuperacao_dados() -> JobConfig:
    """Cria a configuracao do job de dados complementares da carteira de recuperacao."""
    data_hoje = datetime.now().strftime("%Y%m%d")

    return JobConfig(
        nome="credor_a_recuperacao_dados",
        id_cedente=ID_CREDOR_A,
        origem=obter_variavel("ORIGEM_CREDOR_A_RECUPERACAO"),
        destino=obter_variavel("DESTINO_CREDOR_A_RECUPERACAO_DADOS"),
        extensao=".zip",
        padroes_nome=[
            re.compile(rf"^{data_hoje}_REMESSA_DADOS_SENS.VEIS_.*\.zip$", re.IGNORECASE)
        ],
        servidor_destino="automacao",
        tipo_origem="sftp",
        usa_chave_privada=True,
        extrair_zip=True,
        converter_csv=True,
    )
