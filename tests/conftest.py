import logging

import pytest

from src.demo import VARIAVEIS_DEMO, _criar_credenciais, _criar_pastas_destino, preparar_dia
from src.infrastructure.local.infraestrutura_local import InfraestruturaLocal
from src.infrastructure.local.pasta_local import PastaLocalStorage
from src.shared.log_config import configurar_log

configurar_log(None, nivel=logging.WARNING)


@pytest.fixture
def ambiente(monkeypatch, tmp_path):
    """Variaveis de ambiente da demo, apontando para pastas temporarias."""
    for chave, valor in VARIAVEIS_DEMO.items():
        monkeypatch.setenv(chave, valor)
    monkeypatch.setenv("DIRETORIO_DRIVE_INDICADORES", str(tmp_path / "drive"))
    monkeypatch.delenv("RETORNO_CREDOR_I_DATA_REFERENCIA", raising=False)


@pytest.fixture
def infra(ambiente, tmp_path) -> InfraestruturaLocal:
    """Infraestrutura local vazia (sem arquivos publicados)."""
    infra = InfraestruturaLocal(tmp_path / "mundo", _criar_credenciais())
    _criar_pastas_destino(infra)
    return infra


@pytest.fixture
def dia(infra) -> InfraestruturaLocal:
    """Infraestrutura local com os arquivos de um dia de trabalho ja publicados."""
    preparar_dia(infra)
    return infra


@pytest.fixture
def storage(tmp_path) -> PastaLocalStorage:
    return PastaLocalStorage(tmp_path / "rede")
