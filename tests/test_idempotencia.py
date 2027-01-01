import os
from datetime import datetime, timedelta

import pytest

from src.application.use_cases.executar_busca_arquivos import ExecutarBuscaArquivo
from src.domain.models.job_config import JobConfig
from src.infrastructure.local.pasta_local import PastaLocalRemoteClient
from src.infrastructure.repositories.sqlite_logs_repository import SQLiteLogsRepository
from src.jobs.registro import JOBS
from src.runners.cli import rodar_job
from src.runners.logged_execution import executar_com_log


def _rodar(nome, infra):
    return rodar_job(nome, infra, arquivo_log=False)


def test_todos_os_jobs_transferem_uma_vez_e_nada_na_segunda_rodada(dia):
    primeira = {nome: len(_rodar(nome, dia)) for nome in JOBS}
    segunda = {nome: len(_rodar(nome, dia)) for nome in JOBS}

    assert all(qtd > 0 for qtd in primeira.values()), primeira
    assert sum(segunda.values()) == 0, segunda


def test_log_no_banco_impede_reenvio_mesmo_se_o_destino_for_limpo(dia):
    """Alguem importou e apagou o arquivo do destino: o robo nao pode trazer de novo."""
    assert len(_rodar("credor_c_carrinho", dia)) == 2

    destino = dia.pasta_rede(os.environ["DESTINO_CREDOR_C_CARRINHO"])
    for arquivo in destino.iterdir():
        arquivo.unlink()

    assert _rodar("credor_c_carrinho", dia) == []
    assert list(destino.iterdir()) == []


def test_sem_log_o_destino_ainda_protege_pelo_prefixo(dia):
    """Banco de log fora do ar: a checagem por prefixo no destino segura a duplicidade."""
    _rodar("credor_a", dia)
    dia.logs = SQLiteLogsRepository()  # log "zerado"

    assert _rodar("credor_a", dia) == []


def test_zip_extraido_e_removido_e_csv_convertido(dia):
    _rodar("credor_a", dia)
    destino = dia.pasta_rede(os.environ["DESTINO_CREDOR_A"])
    nomes = sorted(p.name for p in destino.iterdir())

    assert all(nome.endswith(".csv") for nome in nomes)
    assert len(nomes) == 3
    conteudo = (destino / nomes[0]).read_bytes()
    assert conteudo.startswith(b"\xef\xbb\xbf")  # UTF-8 com BOM
    assert b"contrato,cpf,nome" in conteudo.splitlines()[0]


def test_mais_recente_do_dia_ignora_versoes_antigas(dia):
    itens = _rodar("credor_c_remessa", dia)
    assert [item["arquivo"] for item in itens] == ["REMESSA_TARDE.zip", "remessa_tarde.txt"]


def test_ftp_move_arquivo_lido_para_pasta_de_processados(dia):
    _rodar("credor_b_pix", dia)
    pasta = dia.pasta_credor("ftp.credor-b.example.com") / "envio"
    assert not list(pasta.glob("*PAGAMENTOS_PIX*"))
    assert list((pasta / "PIX").glob("*PAGAMENTOS_PIX*"))


def test_batimento_copia_das_duas_pastas_de_origem(dia):
    """No original os arquivos da 2a pasta eram buscados na 1a e a copia falhava."""
    itens = _rodar("credor_b_batimento", dia)
    origens = {item["origem"].rsplit("/", 1)[0] for item in itens}
    assert origens == {"/batimento", "/batimento_antigo"}
    assert len(dia.notificador_telegram.enviadas) == 1


def test_complementar_move_arquivos_antigos_para_ok(dia):
    _rodar("credor_h_complementar", dia)
    destino = dia.pasta_rede(os.environ["DESTINO_CREDOR_H_COMPLEMENTAR"])
    ontem = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
    assert (destino / "ok" / f"base_complementar_clientes_assessoria_{ontem}.csv").exists()
    assert len([p for p in destino.iterdir() if p.is_file()]) == 2


def test_retorno_posta_no_credor_e_guarda_backup(dia):
    itens = _rodar("credor_i_retorno", dia)
    postados = sorted(p.name for p in (dia.pasta_credor("sftp.credor-i.example.com") / "Remessa" / "RETORNO").iterdir())

    assert len(itens) == 2
    assert all(nome.endswith("_1_in.txt") for nome in postados)
    backup = dia.pasta_rede(os.environ["BACKUP_RETORNO_CREDOR_I"])
    assert len(list(backup.rglob("*_1_in.txt"))) == 2


def test_conexao_com_credor_e_fechada_mesmo_com_erro_no_meio(dia, monkeypatch):
    import src.application.use_cases.executar_busca_arquivos as caso_de_uso

    def copia_quebrada(*args, **kwargs):
        raise OSError("rede caiu no meio da copia")

    monkeypatch.setattr(caso_de_uso, "copiar_remoto_para_smb", copia_quebrada)

    with pytest.raises(OSError):
        _rodar("credor_a", dia)

    assert dia.clientes_abertos and all(cliente.fechado for cliente in dia.clientes_abertos)
    assert [e["EVENTO_TIPO"] for e in dia.logs.listar_eventos()] == ["ERRO"]


def test_destino_fora_do_ar_nem_abre_conexao_com_o_credor(infra):
    infra.criar_storage = lambda servidor: (_ for _ in ()).throw(OSError("rede fora"))

    with pytest.raises(OSError):
        _rodar("credor_a", infra)

    assert infra.clientes_abertos == []


def test_log_de_execucao_so_registra_quando_ha_acao():
    logs = SQLiteLogsRepository()

    executar_com_log("job", "script", lambda: [], repositorio=logs)
    executar_com_log("job", "script", lambda: [{"arquivo": "a.csv", "origem": "/x/a.csv", "destino": r"\\s\p\a.csv"}],
                     repositorio=logs)
    with pytest.raises(RuntimeError):
        executar_com_log("job", "script", lambda: (_ for _ in ()).throw(RuntimeError("falhou")), repositorio=logs)

    eventos = logs.listar_eventos()
    assert [(e["EVENTO_TIPO"], e["STATUS"]) for e in eventos] == [("TRANSFERENCIA", "SUCESSO"), ("ERRO", "ERRO")]
    assert logs.listar_arquivos_transferidos("job") == {"a.csv"}
    assert logs.listar_arquivos_transferidos("outro_job") == set()


def test_job_com_processamento_especial_nao_roda_no_fluxo_padrao(tmp_path, storage):
    config = JobConfig(
        nome="x", id_cedente=1, origem="/", destino=r"\\s\p", extensao=".csv", padroes_nome=[],
        servidor_destino="automacao", tipo_origem="sftp", processamento_especial="tem regra propria",
    )
    with pytest.raises(NotImplementedError):
        ExecutarBuscaArquivo(PastaLocalRemoteClient(tmp_path / "remoto"), storage, config).executar()
