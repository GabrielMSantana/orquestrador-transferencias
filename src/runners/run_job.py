"""Runner padrao para executar um job configurado."""

from src.application.use_cases.executar_busca_arquivos import ExecutarBuscaArquivo
from src.domain.interfaces.infraestrutura import Infraestrutura
from src.domain.models.job_config import JobConfig
from src.infrastructure.config.settings import resolver_destino_execucao


def executar_job(config: JobConfig, infra: Infraestrutura | None = None) -> list[dict]:
    """Executa um job usando a infraestrutura configurada.

    Recebe:
        config: configuracao do job.
        infra: de onde vem credenciais, origem, destino e log. Sem informar,
            usa a infraestrutura de producao.

    Retorna:
        Lista com arquivos gerados no destino.
    """
    infra = infra or _infra_producao()
    credencial = infra.obter_credencial(config.id_cedente, config.banco)

    if config.usar_origem_banco and credencial.origem_carga:
        config.origem = credencial.origem_carga

    if config.usar_destino_banco and credencial.destino_carga:
        config.destino = credencial.destino_carga

    config.destino = resolver_destino_execucao(config.destino, config.nome)
    if config.destino_ok:
        config.destino_ok = resolver_destino_execucao(config.destino_ok, config.nome + "_ok")

    # O destino abre primeiro: se a rede interna estiver fora, nem conecta no credor.
    servidor_destino = infra.criar_storage(config.servidor_destino)
    cliente_remoto = infra.criar_cliente_remoto(config.tipo_origem, credencial, config.usa_chave_privada)

    try:
        return ExecutarBuscaArquivo(cliente_remoto, servidor_destino, config, infra.logs).executar()
    finally:
        fechar = getattr(cliente_remoto, "fechar", None)
        if fechar:
            fechar()


def _infra_producao() -> Infraestrutura:
    from src.infrastructure.fabrica import InfraestruturaProducao

    return InfraestruturaProducao()
