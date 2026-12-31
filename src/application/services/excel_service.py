"""Conversao de planilhas XLSX para CSV preservando o que o Excel mostra."""

import csv
import io
import re
from datetime import date, datetime, time

from openpyxl import load_workbook


def _formatar_inteiro_com_mascara(valor: int, numero_formatado: str) -> str | None:
    """Formata inteiros preservando zeros a esquerda do Excel.

    Ex.: valor 123 com mascara "00000" vira "00123" (agencia, CPF, contrato).
    """
    mascara = (numero_formatado or "").split(";")[0].strip()
    if re.fullmatch(r"0+", mascara):
        return f"{valor:0{len(mascara)}d}"
    return None


def formatar_celula_excel(celula) -> str:
    """Converte uma celula Excel para texto."""
    valor = celula.value
    if valor is None:
        return ""
    if celula.is_date:
        if isinstance(valor, datetime):
            return valor.strftime("%Y-%m-%d") if valor.time() == time(0, 0) else valor.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(valor, date):
            return valor.strftime("%Y-%m-%d")
    if isinstance(valor, bool):
        return "TRUE" if valor else "FALSE"
    if isinstance(valor, int):
        return _formatar_inteiro_com_mascara(valor, celula.number_format) or str(valor)
    if isinstance(valor, float):
        if valor.is_integer():
            inteiro = int(valor)
            return _formatar_inteiro_com_mascara(inteiro, celula.number_format) or str(inteiro)
        return format(valor, "f").rstrip("0").rstrip(".")
    return str(valor)


def converter_xlsx_para_csv(conteudo_xlsx: bytes) -> bytes:
    """Converte a primeira aba de um XLSX para CSV (UTF-8, virgula) em memoria."""
    workbook = load_workbook(filename=io.BytesIO(conteudo_xlsx), data_only=True, read_only=True)
    try:
        worksheet = workbook.worksheets[0]
        buffer_csv = io.StringIO(newline="")
        writer = csv.writer(buffer_csv, delimiter=",", lineterminator="\n")
        for linha in worksheet.iter_rows():
            writer.writerow([formatar_celula_excel(celula) for celula in linha])
        return buffer_csv.getvalue().encode("utf-8-sig")
    finally:
        workbook.close()
