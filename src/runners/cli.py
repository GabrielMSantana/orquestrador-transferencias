"""Execucao de um job pelo nome, com log em arquivo e log de execucao no banco."""

from src.domain.interfaces.infraestrutura import Infraestrutura
from src.jobs.registro import JOBS
from src.runners.logged_execution import executar_com_log
from src.shared.log_config import configurar_log


def rodar_job(nome: str, infra: Infraestrutura | None = None, arquivo_log: bool = True) -> list[dict]:
    """Executa o job registrado com esse nome.

    Recebe:
        nome: nome do job (ver `python main.py listar`).
        infra: infraestrutura a usar (padrao: producao).
        arquivo_log: grava em logs/<nome>.log alem do terminal.
    """
    if nome not in JOBS:
        raise KeyError(f"Job desconhecido: {nome}. Use `python main.py listar`.")

    configurar_log(f"{nome}.log" if arquivo_log else None)
    if infra is None:
        from src.infrastructure.fabrica import InfraestruturaProducao

        infra = InfraestruturaProducao()

    return executar_com_log(
        nome,
        f"busca_arquivo_{nome}",
        lambda: JOBS[nome].executar(infra),
        repositorio=infra.logs,
    )
