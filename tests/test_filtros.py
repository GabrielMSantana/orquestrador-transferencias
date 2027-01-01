import re
from datetime import date, datetime, timedelta

import pytest

from src.application.services.file_filter_service import compilar_padroes, filtrar_por_padroes
from src.application.services.transfer_service import arquivo_ja_processado
from src.jobs.credor_a import criar_job_credor_a
from src.jobs.credor_i_retorno import montar_caminho_backup, normalizar_nome_retorno
from src.runners.special_jobs import datas_validas_mis, padroes_batimento
from src.shared.filtros_arquivo import extensao_aceita, nome_corresponde, normalizar_extensoes

HOJE = datetime.now().strftime("%Y%m%d")
ONTEM = (date.today() - timedelta(days=1)).strftime("%Y%m%d")


@pytest.mark.parametrize(
    "esperado, nome, aceita",
    [
        (None, "qualquer.txt", True),
        ([], "qualquer.txt", True),
        ("exato.csv", "exato.csv", True),
        ("exato.csv", "exato.csv.bak", False),
        (re.compile(r"^REMESSA_\d+\.zip$"), "REMESSA_01.zip", True),
        ([re.compile(r"^A"), re.compile(r"^B")], "B.txt", True),
        ([re.compile(r"^A"), re.compile(r"^B")], "C.txt", False),
    ],
)
def test_nome_corresponde(esperado, nome, aceita):
    assert nome_corresponde(nome, esperado) is aceita


def test_extensao_aceita_ignora_maiusculas_e_aceita_varias():
    extensoes = normalizar_extensoes((".CSV", ".txt"))
    assert extensao_aceita("base.csv", extensoes)
    assert extensao_aceita("BASE.TXT", extensoes)
    assert not extensao_aceita("base.zip", extensoes)
    assert extensao_aceita("sem_filtro.bin", normalizar_extensoes(None))


def test_filtrar_por_padroes_compilados_sem_diferenciar_maiusculas():
    padroes = compilar_padroes([r"^remessa_.*\.zip$"])
    assert filtrar_por_padroes(["REMESSA_1.zip", "retirada.zip"], padroes) == ["REMESSA_1.zip"]


def test_job_do_credor_a_so_aceita_arquivos_do_dia(ambiente):
    padroes = criar_job_credor_a().padroes_nome
    assert nome_corresponde(f"{HOJE}_REMESSA_0001.zip", padroes)
    assert nome_corresponde(f"{HOJE}_TELEFONES_BLOQUEADOS_X.zip", padroes)
    assert not nome_corresponde(f"{ONTEM}_REMESSA_0001.zip", padroes)
    assert not nome_corresponde(f"{HOJE}_OUTRO_0001.zip", padroes)


def test_batimento_aceita_data_nos_dois_formatos_do_credor():
    padroes = padroes_batimento(date(2026, 3, 15))
    assert nome_corresponde("BAT_ACORDO_PGTO_20260301.txt", padroes)
    assert nome_corresponde("BAT_CONTRATOS_31032026.txt", padroes)
    assert not nome_corresponde("BAT_CONTRATOS_31022026.txt", padroes)
    assert not nome_corresponde("BAT_ACORDO_20260401.txt", padroes)


def test_mis_aceita_hoje_e_ontem():
    assert datas_validas_mis(date(2026, 1, 1)) == ["20260101", "20251231"]


def test_prefixo_reconhece_zip_ja_extraido():
    assert arquivo_ja_processado("20260101_REMESSA_1.zip", ["20260101_REMESSA_1.csv"])
    assert not arquivo_ja_processado("20260101_REMESSA_2.zip", ["20260101_REMESSA_1.csv"])


@pytest.mark.parametrize(
    "original, esperado",
    [
        ("20260115_093000_ASSESSORIA_ACIONAMENTOS_v2.txt", "20260115_093000_ASSESSORIA_ACIONAMENTOS_1_in.txt"),
        ("20260115_093000_assessoria_seg_phone_final.txt", "20260115_093000_ASSESSORIA_SEG_PHONE_1_in.txt"),
        ("20260115_093000_OUTRO_RELATORIO.txt", None),
        ("relatorio.txt", None),
    ],
)
def test_normaliza_nome_do_retorno(original, esperado):
    assert normalizar_nome_retorno(original) == esperado


def test_retorno_de_outro_dia_e_ignorado():
    assert normalizar_nome_retorno("20260115_093000_ASSESSORIA_PHONE.txt", "20260116") is None


def test_backup_do_retorno_separa_segmento_e_mes():
    base = r"\\srv\backup"
    assert montar_caminho_backup(base, "20260315_090000_ASSESSORIA_PHONE_1_in.txt") == (
        r"\\srv\backup\Credor I\Março\20260315_090000_ASSESSORIA_PHONE_1_in.txt"
    )
    assert montar_caminho_backup(base, "20260115_090000_ASSESSORIA_SEG_PHONE_1_in.txt") == (
        r"\\srv\backup\Credor I Segmento\Jan Segmento\20260115_090000_ASSESSORIA_SEG_PHONE_1_in.txt"
    )
