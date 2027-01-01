import hashlib
import json
import os
import time
from datetime import date, datetime

from src.application.services.manifesto_service import (
    calcular_sha256,
    carregar_manifesto,
    gerar_assinatura_remota,
    gerar_nome_com_timestamp,
    nome_arquivo_contem_data,
    registrar_manifesto,
)
from src.runners.cli import rodar_job
from src.runners.special_jobs import NOME_ARQUIVO_CONTROLE_MANIFESTO


def test_sha256_igual_ao_hashlib_mesmo_em_arquivo_maior_que_o_buffer(storage, monkeypatch):
    import src.application.services.manifesto_service as manifesto

    monkeypatch.setattr(manifesto, "TAMANHO_BUFFER_HASH", 1000)  # forca varios blocos
    conteudo = os.urandom(10_500)
    storage.criar_pasta(r"\\srv\p")
    with storage.abrir_arquivo(r"\\srv\p\a.bin", "wb") as arquivo:
        arquivo.write(conteudo)

    assert calcular_sha256(storage, r"\\srv\p\a.bin") == hashlib.sha256(conteudo).hexdigest()


def test_manifesto_so_considera_registros_do_dia(storage):
    storage.criar_pasta(r"\\srv\p")
    caminho = r"\\srv\p\.manifesto.jsonl"
    registrar_manifesto(storage, caminho, "a|1|1", "h1", "a.csv", "a_x.csv", 1)
    with storage.abrir_arquivo(caminho, "ab") as arquivo:
        arquivo.write(b'{"assinatura_remota": "velho|1|1", "processado_em": "2020-01-01T10:00:00"}\n')
        arquivo.write(b"linha corrompida\n")

    assinaturas, hashes, mtimes = carregar_manifesto(storage, caminho)

    assert assinaturas == {"a|1|1"}
    assert hashes == {"h1"}
    assert mtimes == {"a.csv": 1}
    assert carregar_manifesto(storage, caminho, date(2020, 1, 1))[0] == {"velho|1|1"}


def test_manifesto_inexistente_volta_vazio(storage):
    assert carregar_manifesto(storage, r"\\srv\nada\.manifesto.jsonl") == (set(), set(), {})


def test_nome_sem_data_ganha_data_e_hora_da_origem():
    assert nome_arquivo_contem_data("pagamentos_20260101.csv")
    assert not nome_arquivo_contem_data("acordos.csv")
    assert not nome_arquivo_contem_data("lote_123456789.csv")  # 9 digitos nao e data
    assert gerar_nome_com_timestamp("acordos.csv", datetime(2026, 1, 2, 3, 4, 5)) == "acordos_20260102_030405.csv"
    assert gerar_assinatura_remota("a.csv", 10, 1700000000.9) == "a.csv|10|1700000000"


def test_credor_e_grava_hash_no_manifesto_e_nao_repete(dia):
    itens = rodar_job("credor_e", dia, arquivo_log=False)
    destino = dia.pasta_rede(os.environ["DESTINO_CREDOR_E"])
    registros = [json.loads(linha) for linha in (destino / NOME_ARQUIVO_CONTROLE_MANIFESTO).read_text().splitlines()]

    assert len(itens) == len(registros) == 2
    for registro in registros:
        arquivo = destino / registro["nome_gerado"]
        assert hashlib.sha256(arquivo.read_bytes()).hexdigest() == registro["sha256"]
    assert any(r["nome_gerado"].startswith("acordos_") for r in registros)  # sem data -> ganhou timestamp

    assert rodar_job("credor_e", dia, arquivo_log=False) == []


def test_credor_e_copia_de_novo_se_o_credor_republicar_o_arquivo(dia):
    rodar_job("credor_e", dia, arquivo_log=False)

    origem = dia.pasta_credor("sftp.credor-e.example.com") / "exportacao" / "acordos.csv"
    origem.write_bytes(origem.read_bytes() + b"9999,1,Cliente Novo,1,2026-12-10\r\n")
    novo_mtime = time.time() + 120
    os.utime(origem, (novo_mtime, novo_mtime))

    itens = rodar_job("credor_e", dia, arquivo_log=False)
    assert len(itens) == 1
    assert itens[0]["origem"].endswith("/acordos.csv")


def test_credor_e_busca_o_arquivo_de_mesmo_nome_no_dia_seguinte(dia):
    """O log do primeiro dia nao pode bloquear o arquivo de mesmo nome do dia seguinte."""
    rodar_job("credor_e", dia, arquivo_log=False)
    destino = dia.pasta_rede(os.environ["DESTINO_CREDOR_E"])
    (destino / NOME_ARQUIVO_CONTROLE_MANIFESTO).unlink()  # o manifesto so vale para o dia

    # virou o dia e o credor ainda nao publicou nada: nao repete
    assert rodar_job("credor_e", dia, arquivo_log=False) == []

    origem = dia.pasta_credor("sftp.credor-e.example.com") / "exportacao" / "acordos.csv"
    amanha = time.time() + 86400
    os.utime(origem, (amanha, amanha))

    itens = rodar_job("credor_e", dia, arquivo_log=False)
    assert [item["origem"].rsplit("/", 1)[1] for item in itens] == ["acordos.csv"]
