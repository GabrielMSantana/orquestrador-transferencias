import io
from datetime import datetime

from openpyxl import Workbook

from src.application.services.csv_service import (
    converter_bytes_para_utf8_virgula,
    converter_csv_smb_para_utf8_virgula,
    detectar_delimitador_robusto,
    regravar_como_excel_smb,
    validar_csv_virgula,
)
from src.application.services.excel_service import converter_xlsx_para_csv

PASTA = r"\\srv\p"


def _gravar(storage, nome, conteudo: bytes) -> str:
    storage.criar_pasta(PASTA)
    caminho = f"{PASTA}\\{nome}"
    with storage.abrir_arquivo(caminho, "wb") as arquivo:
        arquivo.write(conteudo)
    return caminho


def test_detecta_delimitador_pela_consistencia_de_colunas():
    assert detectar_delimitador_robusto("a;b;c\n1;2,5;3\n4;5;6") == ";"
    assert detectar_delimitador_robusto("a|b\n1|2") == "|"
    assert detectar_delimitador_robusto("a\tb\tc\n1\t2\t3") == "\t"
    assert detectar_delimitador_robusto("sem separador") == ";"


def test_converte_ansi_ponto_e_virgula_para_utf8_virgula_preservando_acentos():
    original = "nome;valor\nJoão;10,50\nConceição;3,00\n".encode("cp1252")
    convertido = converter_bytes_para_utf8_virgula(original)

    assert convertido.startswith(b"\xef\xbb\xbf")
    texto = convertido.decode("utf-8-sig").splitlines()
    assert texto == ["nome,valor", 'João,"10,50"', 'Conceição,"3,00"']
    assert validar_csv_virgula(convertido)


def test_conversao_no_destino_remove_arquivo_que_nao_vira_csv_valido(storage):
    caminho = _gravar(storage, "lista.csv", b"so_uma_coluna\n1\n2\n")
    assert converter_csv_smb_para_utf8_virgula(storage, caminho) is False
    assert not storage.existe(caminho)


def test_conversao_no_destino_sobrescreve_o_arquivo(storage):
    caminho = _gravar(storage, "base.csv", "a;b\n1;2\n".encode("cp1252"))
    assert converter_csv_smb_para_utf8_virgula(storage, caminho) is True
    with storage.abrir_arquivo(caminho) as arquivo:
        assert arquivo.read().decode("utf-8-sig").splitlines() == ["a,b", "1,2"]


def test_regrava_no_formato_do_excel(storage):
    caminho = _gravar(storage, "base.csv", "a,b\nÇ,2\n".encode("utf-8-sig"))
    assert regravar_como_excel_smb(storage, caminho) is True
    with storage.abrir_arquivo(caminho) as arquivo:
        assert arquivo.read() == "a;b\r\nÇ;2\r\n".encode("cp1252")
    assert not storage.existe(caminho + ".tmp")


def test_xlsx_para_csv_preserva_zeros_a_esquerda_datas_e_decimais():
    wb = Workbook()
    ws = wb.active
    ws.append(["agencia", "valor", "data", "data_hora", "ativo", "vazio"])
    ws.append([7, 10.5, datetime(2026, 1, 2), datetime(2026, 1, 2, 13, 45), True, None])
    ws["A2"].number_format = "0000"
    buffer = io.BytesIO()
    wb.save(buffer)

    linhas = converter_xlsx_para_csv(buffer.getvalue()).decode("utf-8-sig").splitlines()

    assert linhas[1] == "0007,10.5,2026-01-02,2026-01-02 13:45:00,TRUE,"
