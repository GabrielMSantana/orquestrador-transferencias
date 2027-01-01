"""Registro de todos os jobs: nome -> funcao que executa.

E a lista usada pelo `main.py` (executar e listar) e pela demo. Os scripts
de `scripts/` continuam existindo como entrada de cada job no Agendador de
Tarefas do Windows.
"""

from collections.abc import Callable
from dataclasses import dataclass

from src.domain.interfaces.infraestrutura import Infraestrutura
from src.jobs.credor_a import criar_job_credor_a
from src.jobs.credor_a_variantes import (
    criar_job_credor_a_digital,
    criar_job_credor_a_especial,
    criar_job_credor_a_parceiro,
    criar_job_credor_a_recuperacao,
    criar_job_credor_a_recuperacao_dados,
)
from src.jobs.credor_c import (
    criar_job_credor_c_carrinho,
    criar_job_credor_c_ocorrencia,
    criar_job_credor_c_remessa,
)
from src.jobs.credor_f import criar_job_credor_f
from src.jobs.credor_g import criar_job_credor_g
from src.jobs.credor_h import criar_job_credor_h, criar_job_credor_h_complementar
from src.jobs.credor_i_retorno import executar_retorno_credor_i
from src.runners import special_jobs
from src.runners.run_job import executar_job


@dataclass(frozen=True)
class JobRegistrado:
    nome: str
    credor: str
    descricao: str
    executar: Callable[[Infraestrutura | None], list[dict]]


def _padrao(fabrica) -> Callable[[Infraestrutura | None], list[dict]]:
    """Job que roda no fluxo padrao (ExecutarBuscaArquivo)."""
    return lambda infra=None: executar_job(fabrica(), infra)


JOBS: dict[str, JobRegistrado] = {
    job.nome: job
    for job in [
        JobRegistrado("credor_a", "A", "SFTP com chave: remessa, retirada e bloqueados (ZIP -> CSV)", _padrao(criar_job_credor_a)),
        JobRegistrado("credor_a_parceiro", "A", "carteira parceira (ZIP -> CSV)", _padrao(criar_job_credor_a_parceiro)),
        JobRegistrado("credor_a_digital", "A", "carteira digital (ZIP -> CSV)", _padrao(criar_job_credor_a_digital)),
        JobRegistrado("credor_a_especial", "A", "carteira especial (ZIP -> CSV)", _padrao(criar_job_credor_a_especial)),
        JobRegistrado("credor_a_recuperacao", "A", "carteira recuperacao (ZIP -> CSV)", _padrao(criar_job_credor_a_recuperacao)),
        JobRegistrado("credor_a_recuperacao_dados", "A", "dados complementares (ZIP -> CSV)", _padrao(criar_job_credor_a_recuperacao_dados)),
        JobRegistrado("credor_b_pix", "B", "FTP: pagamentos Pix do dia, move lidos para PIX/", special_jobs.executar_credor_b_pix),
        JobRegistrado("credor_b_retirada", "B", "FTP: retirada do dia, com pasta alternativa", special_jobs.executar_credor_b_retirada),
        JobRegistrado("credor_b_batimento", "B", "FTP: batimento do mes em 2 pastas + Telegram", special_jobs.executar_credor_b_batimento),
        JobRegistrado("credor_b_indicadores", "B", "FTP: planilha de indicadores + drive + e-mail", special_jobs.executar_credor_b_indicadores),
        JobRegistrado("credor_c_carrinho", "C", "SFTP: carrinho abandonado (ZIP)", _padrao(criar_job_credor_c_carrinho)),
        JobRegistrado("credor_c_ocorrencia", "C", "SFTP: ocorrencias (ZIP)", _padrao(criar_job_credor_c_ocorrencia)),
        JobRegistrado("credor_c_remessa", "C", "SFTP: so a remessa mais recente do dia", _padrao(criar_job_credor_c_remessa)),
        JobRegistrado("credor_c_mis", "C", "SFTP: TXT de dentro dos ZIPs para o MIS", special_jobs.executar_credor_c_mis),
        JobRegistrado("credor_d", "D", "SFTP: planilha XLSX (D-2) -> CSV com nome padrao", special_jobs.executar_credor_d),
        JobRegistrado("credor_e", "E", "SFTP: manifesto + SHA-256 (area de relatorios)", lambda infra=None: special_jobs.executar_credor_e("relatorios", infra)),
        JobRegistrado("credor_e_automacao", "E", "SFTP: manifesto + SHA-256 (area de automacao)", lambda infra=None: special_jobs.executar_credor_e("automacao", infra)),
        JobRegistrado("credor_f", "F", "SFTP: CSV de pagamentos -> UTF-8 virgula", _padrao(criar_job_credor_f)),
        JobRegistrado("credor_g", "G", "SFTP com chave: parcelas e remessa (ZIP -> CSV)", _padrao(criar_job_credor_g)),
        JobRegistrado("credor_h", "H", "SFTP: telefones bloqueados (CSV)", _padrao(criar_job_credor_h)),
        JobRegistrado("credor_h_complementar", "H", "SFTP: bases complementares + organiza pasta ok", _padrao(criar_job_credor_h_complementar)),
        JobRegistrado("credor_h_carga", "H", "rede -> rede: base diaria, com retry em arquivo bloqueado", special_jobs.executar_credor_h_carga),
        JobRegistrado("credor_i_retorno", "I", "SFTP -> SFTP: retornos do discador com nome normalizado + backup", executar_retorno_credor_i),
    ]
}
