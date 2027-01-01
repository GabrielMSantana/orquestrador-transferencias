"""Demo: roda os 23 jobs reais contra pastas locais, sem rede e sem banco.

Monta um "dia de trabalho" falso:
- 10 servidores de credores (SFTP/FTP) viram pastas em <raiz>/credores/<host>
- 3 servidores de rede (SMB) viram pastas em <raiz>/rede/<servidor>
- o log de execucao (e de idempotencia) vai para um SQLite

Depois roda todos os jobs duas vezes. Na segunda rodada nada pode ser
transferido de novo.
"""

from __future__ import annotations

import csv
import io
import logging
import os
import shutil
import tempfile
import time
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

from src.domain.models.credencial_remota import CredencialRemota
from src.infrastructure.local.infraestrutura_local import InfraestruturaLocal
from src.infrastructure.repositories.sqlite_logs_repository import SQLiteLogsRepository
from src.jobs import cedentes
from src.shared.log_config import configurar_log

HOSTS = {
    cedentes.ID_CREDOR_A: "sftp.credor-a.example.com",
    cedentes.ID_CREDOR_A_PARCEIRO: "sftp.credor-a-parceiro.example.com",
    cedentes.ID_CREDOR_B: "ftp.credor-b.example.com",
    cedentes.ID_CREDOR_C: "sftp.credor-c.example.com",
    cedentes.ID_CREDOR_D: "sftp.credor-d.example.com",
    cedentes.ID_CREDOR_E: "sftp.credor-e.example.com",
    cedentes.ID_CREDOR_F: "sftp.credor-f.example.com",
    cedentes.ID_CREDOR_G: "sftp.credor-g.example.com",
    cedentes.ID_CREDOR_H: "sftp.credor-h.example.com",
    cedentes.ID_DISCADOR: "sftp.discador.example.com",
    cedentes.ID_CREDOR_I: "sftp.credor-i.example.com",
}

AUTOMACAO = r"\\srv-automacao\automacao"
CARGA = r"\\srv-carga\carga"
RELATORIOS = r"\\srv-relatorios\relatorios"

# Mesmas variaveis do .env.example, apontando para as pastas da demo.
VARIAVEIS_DEMO = {
    "MODO_TESTE": "false",
    "SEGUNDOS_ESPERA_ARQUIVO_ESTAVEL": "0",
    "ORIGEM_CREDOR_A": "/saida/principal",
    "DESTINO_CREDOR_A": AUTOMACAO + r"\credor_a\carga",
    "ORIGEM_CREDOR_A_PARCEIRO": "/saida/parceiro",
    "DESTINO_CREDOR_A_PARCEIRO": AUTOMACAO + r"\credor_a\parceiro",
    "ORIGEM_CREDOR_A_DIGITAL": "/saida/digital",
    "DESTINO_CREDOR_A_DIGITAL": AUTOMACAO + r"\credor_a\digital",
    "ORIGEM_CREDOR_A_ESPECIAL": "/saida/especial",
    "DESTINO_CREDOR_A_ESPECIAL": AUTOMACAO + r"\credor_a\especial",
    "ORIGEM_CREDOR_A_RECUPERACAO": "/saida/recuperacao",
    "DESTINO_CREDOR_A_RECUPERACAO": AUTOMACAO + r"\credor_a\recuperacao",
    "DESTINO_CREDOR_A_RECUPERACAO_DADOS": AUTOMACAO + r"\credor_a\recuperacao_dados",
    "DESTINO_CREDOR_B_PIX": CARGA + r"\credor_b\pagamentos_pix",
    "DESTINO_CREDOR_B_RETIRADA": AUTOMACAO + r"\credor_b\retirada",
    "ORIGEM_CREDOR_B_BATIMENTO": "/batimento",
    "ORIGEM_CREDOR_B_BATIMENTO_2": "/batimento_antigo",
    "DESTINO_CREDOR_B_BATIMENTO": CARGA + r"\credor_b\batimento",
    "DESTINO_CREDOR_B_INDICADORES": CARGA + r"\credor_b\indicadores",
    "ORIGEM_CREDOR_C_CARRINHO": "/carrinho",
    "DESTINO_CREDOR_C_CARRINHO": AUTOMACAO + r"\credor_c\carrinho",
    "ORIGEM_CREDOR_C_OCORRENCIA": "/ocorrencia",
    "DESTINO_CREDOR_C_OCORRENCIA": AUTOMACAO + r"\credor_c\ocorrencia",
    "ORIGEM_CREDOR_C_REMESSA": "/remessa",
    "DESTINO_CREDOR_C_REMESSA": AUTOMACAO + r"\credor_c\remessa",
    "ORIGEM_CREDOR_C_MIS": "/mis",
    "DESTINO_CREDOR_C_MIS": RELATORIOS + r"\credor_c",
    "ORIGEM_CREDOR_D": "/boletos",
    "DESTINO_CREDOR_D": AUTOMACAO + r"\credor_d\boletos",
    "ORIGEM_CREDOR_E": "/exportacao",
    "DESTINO_CREDOR_E": RELATORIOS + r"\credor_e",
    "DESTINO_CREDOR_E_AUTOMACAO": AUTOMACAO + r"\credor_e",
    "ORIGEM_CREDOR_F": "/pagamentos",
    "DESTINO_CREDOR_F": AUTOMACAO + r"\credor_f\pagamentos",
    "ORIGEM_CREDOR_G": "/remessa",
    "DESTINO_CREDOR_G": AUTOMACAO + r"\credor_g\carga",
    "ORIGEM_CREDOR_H": "/diario",
    "DESTINO_CREDOR_H": AUTOMACAO + r"\credor_h\blocklist",
    "DESTINO_CREDOR_H_COMPLEMENTAR": AUTOMACAO + r"\credor_h\complementar",
    "ORIGEM_CREDOR_H_CARGA": CARGA + r"\credor_h\diario",
    "DESTINO_CREDOR_H_CARGA": AUTOMACAO + r"\credor_h\carga",
    "DESTINO_CREDOR_H_CARGA_OK": AUTOMACAO + r"\credor_h\carga\ok",
    "ORIGEM_RETORNO_DISCADOR": "/Exportacao",
    "DESTINO_RETORNO_CREDOR_I": "/Remessa/RETORNO",
    "BACKUP_RETORNO_CREDOR_I": AUTOMACAO + r"\retornos",
}

# Pastas de destino que ja existem no servidor real (o robo nao cria todas).
PASTAS_EXTRAS = [
    AUTOMACAO + r"\credor_h\complementar\ok",
    CARGA + r"\credor_b\batimento\ok",
]


def _criar_credenciais() -> dict[int, CredencialRemota]:
    credenciais = {}
    for id_cedente, host in HOSTS.items():
        credenciais[id_cedente] = CredencialRemota(
            hostname=host,
            usuario="usuario_demo",
            senha="chave_demo.pem",
            porta=21 if host.startswith("ftp") else 22,
            nome_cedente=host.split(".")[1],
            origem_carga="/envio" if id_cedente == cedentes.ID_CREDOR_B else None,
        )
    return credenciais


# ---------------------------------------------------------------- arquivos


def _csv_bytes(linhas: list[list[str]], separador: str = ";", encoding: str = "cp1252") -> bytes:
    saida = io.StringIO(newline="")
    csv.writer(saida, delimiter=separador, lineterminator="\r\n").writerows(linhas)
    return saida.getvalue().encode(encoding)


def _linhas_clientes(qtd: int, semente: int) -> list[list[str]]:
    linhas = [["contrato", "cpf", "nome", "valor", "vencimento"]]
    for i in range(qtd):
        n = semente * 1000 + i
        linhas.append([f"{n:010d}", f"{n:011d}", f"Cliente Ficticio {n}", f"{100 + i},{i % 100:02d}", "2026-12-10"])
    return linhas


def _zip_bytes(arquivos: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zip_ref:
        for nome, conteudo in arquivos.items():
            zip_ref.writestr(nome, conteudo)
    return buffer.getvalue()


def _xlsx_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(["agencia", "contrato", "valor", "emissao"])
    for i in range(1, 6):
        ws.append([i * 7, 1000 + i, 150.5 * i, datetime(2026, 1, i)])
        ws.cell(row=i + 1, column=1).number_format = "0000"
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _gravar(pasta: Path, nome: str, conteudo: bytes, mtime: datetime | None = None) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / nome
    caminho.write_bytes(conteudo)
    if mtime:
        ts = mtime.timestamp()
        os.utime(caminho, (ts, ts))


def _zip_com_csv(nome_zip: str, semente: int, qtd: int = 50) -> bytes:
    return _zip_bytes({Path(nome_zip).stem + ".csv": _csv_bytes(_linhas_clientes(qtd, semente))})


def preparar_dia(infra: InfraestruturaLocal) -> int:
    """Cria os arquivos que os credores "publicaram" hoje. Devolve quantos."""
    hoje = date.today()
    ontem = hoje - timedelta(days=1)
    h, o = hoje.strftime("%Y%m%d"), ontem.strftime("%Y%m%d")
    total = 0

    def credor(id_cedente: int, pasta: str) -> Path:
        return infra.pasta_credor(HOSTS[id_cedente]) / pasta.strip("/")

    def gravar(pasta: Path, nome: str, conteudo: bytes, mtime: datetime | None = None) -> None:
        nonlocal total
        _gravar(pasta, nome, conteudo, mtime)
        total += 1

    # Credor A: ZIPs do dia com CSV separado por ";" em ANSI (vira UTF-8 com ",")
    a = cedentes.ID_CREDOR_A
    for nome in (f"{h}_REMESSA_0001.zip", f"{h}_RETIRADA_0001.zip", f"{h}_TELEFONES_BLOQUEADOS_0001.zip"):
        gravar(credor(a, "/saida/principal"), nome, _zip_com_csv(nome, 1))
    gravar(credor(a, "/saida/principal"), f"{o}_REMESSA_0001.zip", _zip_com_csv("antigo", 1))  # de ontem: ignorado
    gravar(credor(a, "/saida/principal"), "LEIA-ME.txt", b"arquivo fora do padrao")  # ignorado
    for nome in (f"{h}_REMESSA_PARCEIRO_0002.zip", f"{h}_TELEFONE_0002.zip"):
        gravar(credor(cedentes.ID_CREDOR_A_PARCEIRO, "/saida/parceiro"), nome, _zip_com_csv(nome, 2))
    gravar(credor(a, "/saida/digital"), f"{h}_RETIRADA_0003.zip", _zip_com_csv(f"{h}_RETIRADA_0003", 3))
    gravar(credor(a, "/saida/especial"), f"{h}_RETIRADA_0001_OUT_A.zip", _zip_com_csv(f"{h}_RETIRADA_0001_OUT_A", 4))
    gravar(credor(a, "/saida/recuperacao"), f"{h}_REMESSA_PARCEIRO_0004.zip", _zip_com_csv(f"{h}_REMESSA_PARCEIRO_0004", 5))
    gravar(credor(a, "/saida/recuperacao"), f"{h}_REMESSA_DADOS_SENSIVEIS_0004.zip", _zip_com_csv(f"{h}_REMESSA_DADOS_SENSIVEIS_0004", 6))

    # Credor B (FTP)
    b = cedentes.ID_CREDOR_B
    gravar(credor(b, "/envio"), f"{h}_PAGAMENTOS_PIX_01.txt", b"pix;123;10,00\r\n")
    gravar(credor(b, "/envio/Carga"), f"RET_DISTRIBUICAO_{h}.txt", b"contrato;acao\r\n0001;RETIRAR\r\n")
    ref = ontem.strftime("%Y%m")
    ontem_meio_dia = datetime.combine(ontem, datetime.min.time()) + timedelta(hours=12)
    gravar(credor(b, "/batimento"), f"BAT_ACORDO_PGTO_{ref}01.txt", b"acordo;valor\r\n", ontem_meio_dia)
    gravar(credor(b, "/batimento_antigo"), f"BAT_CONTRATOS_01{ref[4:]}{ref[:4]}.txt", b"contrato\r\n", ontem_meio_dia)
    gravar(credor(b, "/envio"), f"INDICADORES_CICLO_1_Oficial_{h}.xlsx", _xlsx_bytes())

    # Credor C
    c = cedentes.ID_CREDOR_C
    gravar(credor(c, "/carrinho"), f"TXT_CONSULTA_CARRINHO_{h}_01.zip", _zip_bytes({f"carrinho_{h}.txt": b"cpf;produto\r\n"}))
    gravar(credor(c, "/ocorrencia"), f"TXT_CONSULTA_OCORRENCIA_{h}_01.zip", _zip_bytes({f"ocorrencia_{h}.txt": b"cpf;ocorrencia\r\n"}))
    hoje_cedo = datetime.combine(hoje, datetime.min.time())
    gravar(credor(c, "/remessa"), "REMESSA_MANHA.zip", _zip_bytes({"remessa_manha.txt": b"v1"}), hoje_cedo + timedelta(hours=1))
    gravar(credor(c, "/remessa"), "REMESSA_TARDE.zip", _zip_bytes({"remessa_tarde.txt": b"v2"}), hoje_cedo + timedelta(hours=2))
    gravar(credor(c, "/remessa"), "REMESSA_ONTEM.zip", _zip_bytes({"remessa_ontem.txt": b"v0"}), ontem_meio_dia)
    gravar(credor(c, "/mis/Carrinho_Abandonado"), f"CARRINHO_{h}.zip", _zip_bytes({f"pasta/carrinho_mis_{h}.txt": b"mis"}))
    gravar(
        credor(c, "/mis/Ocorrencias_dia_anterior"),
        f"OCORRENCIAS_{o}.zip",
        # entrada maliciosa: tenta escrever fora da pasta de destino (zip slip)
        _zip_bytes({f"ocorrencias_mis_{o}.txt": b"mis", "../../../fora_da_pasta.txt": b"nao pode sair da pasta"}),
    )

    # Credor D: planilha publicada ha 2 dias (D-2), agencia com zeros a esquerda
    dois_dias = datetime.combine(hoje - timedelta(days=2), datetime.min.time()) + timedelta(hours=9)
    gravar(credor(cedentes.ID_CREDOR_D, "/boletos"), "BOLETOS GERADOS ASSESSORIA 0001.xlsx", _xlsx_bytes(), dois_dias)

    # Credor E: um arquivo sem data no nome (ganha data/hora) e um com data
    e = cedentes.ID_CREDOR_E
    gravar(credor(e, "/exportacao"), "acordos.csv", _csv_bytes(_linhas_clientes(30, 7), ","))
    gravar(credor(e, "/exportacao"), f"pagamentos_{h}.csv", _csv_bytes(_linhas_clientes(30, 8), ","))

    # Credor F, G
    gravar(credor(cedentes.ID_CREDOR_F, "/pagamentos"), f"Pagamento_Assessoria_{hoje.strftime('%d%m%Y')}.csv",
           _csv_bytes(_linhas_clientes(40, 9)))
    for nome in (f"{h}_PARCELAS_01.zip", f"{h}_REMESSA_01.zip"):
        gravar(credor(cedentes.ID_CREDOR_G, "/remessa"), nome, _zip_com_csv(nome, 10))

    # Credor H
    hh = cedentes.ID_CREDOR_H
    gravar(credor(hh, "/diario"), f"base_blocklist_telefones_{h}.csv", _csv_bytes([["telefone", "motivo"], ["11999990000", "pedido do cliente"], ["11988880000", "procon"]]))
    for nome in (f"base_complementar_clientes_assessoria_{h}.csv", f"base_complementar_clientes_email_assessoria_{h}.csv"):
        gravar(credor(hh, "/diario"), nome, _csv_bytes(_linhas_clientes(20, 11)))
    # arquivo de ontem que ainda esta na pasta principal: vai para ok/
    _gravar(infra.pasta_rede(VARIAVEIS_DEMO["DESTINO_CREDOR_H_COMPLEMENTAR"]),
            f"base_complementar_clientes_assessoria_{o}.csv", b"ontem")
    gravar(infra.pasta_rede(VARIAVEIS_DEMO["ORIGEM_CREDOR_H_CARGA"]), f"Base_diaria_para_integracao{h}.csv",
           _csv_bytes(_linhas_clientes(25, 12)))
    _gravar(infra.pasta_rede(VARIAVEIS_DEMO["DESTINO_CREDOR_H_CARGA"]), f"Base_diaria_para_integracao{o}.csv", b"ontem")

    # Credor I: retornos exportados pelo discador
    d = cedentes.ID_DISCADOR
    gravar(credor(d, "/Exportacao"), f"{h}_093000_ASSESSORIA_ACIONAMENTOS_v2.txt", b"acionamentos")
    gravar(credor(d, "/Exportacao"), f"{h}_093500_ASSESSORIA_SEG_PHONE_final.txt", b"telefones")
    gravar(credor(d, "/Exportacao"), "relatorio_interno.txt", b"nao e retorno")  # ignorado
    credor(cedentes.ID_CREDOR_I, "/Remessa/RETORNO").mkdir(parents=True, exist_ok=True)

    return total


def _criar_pastas_destino(infra: InfraestruturaLocal) -> None:
    for chave, valor in VARIAVEIS_DEMO.items():
        if chave.startswith(("DESTINO_", "BACKUP_")) and valor.startswith("\\"):
            infra.pasta_rede(valor).mkdir(parents=True, exist_ok=True)
    for pasta in PASTAS_EXTRAS:
        infra.pasta_rede(pasta).mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- execucao


def executar_demo(pasta: str | None = None, manter: bool = False, verboso: bool = False) -> dict:
    from src.jobs.registro import JOBS
    from src.runners.cli import rodar_job

    configurar_log(None, nivel=logging.INFO if verboso else logging.WARNING)
    os.environ.update(VARIAVEIS_DEMO)

    raiz = Path(pasta) if pasta else Path(tempfile.mkdtemp(prefix="orquestrador_demo_"))
    if raiz.exists() and pasta:
        shutil.rmtree(raiz)
    raiz.mkdir(parents=True, exist_ok=True)
    os.environ["DIRETORIO_DRIVE_INDICADORES"] = str(raiz / "drive_planejamento")

    logs = SQLiteLogsRepository(str(raiz / "logs_execucao.db"))
    infra = InfraestruturaLocal(raiz, _criar_credenciais(), logs)
    _criar_pastas_destino(infra)
    publicados = preparar_dia(infra)

    inicio = time.perf_counter()
    rodadas: list[dict[str, int]] = []
    for _ in range(2):
        resultado = {}
        for nome in JOBS:
            resultado[nome] = len(rodar_job(nome, infra, arquivo_log=False) or [])
        rodadas.append(resultado)
    duracao = time.perf_counter() - inicio

    resumo = {
        "pasta": str(raiz),
        "credores": len({job.credor for job in JOBS.values()}),
        "jobs": len(JOBS),
        "arquivos_publicados": publicados,
        "primeira_rodada": rodadas[0],
        "segunda_rodada": rodadas[1],
        "transferidos_1": sum(rodadas[0].values()),
        "transferidos_2": sum(rodadas[1].values()),
        "eventos_log": len(logs.listar_eventos()),
        "telegram": len(infra.notificador_telegram.enviadas),
        "email": len(infra.notificador_email.enviadas),
        # a entrada "../../../fora_da_pasta.txt" so pode existir dentro da pasta de destino
        "zip_slip_bloqueado": all(
            caminho.parent.name == "ACIONAMENTOS" for caminho in raiz.rglob("fora_da_pasta.txt")
        ),
        "temporarios_restantes": len(list((raiz / "rede").rglob("*.tmp"))),
        "conexoes_abertas": sum(1 for cliente in infra.clientes_abertos if not cliente.fechado),
        "duracao_s": round(duracao, 2),
    }

    _imprimir(resumo, JOBS)
    logs.fechar()
    if not manter:
        shutil.rmtree(raiz, ignore_errors=True)
    return resumo


def _imprimir(resumo: dict, jobs) -> None:
    print()
    print(f"{'job':<28}{'credor':<8}{'1a rodada':>10}{'2a rodada':>11}")
    print("-" * 57)
    for nome, job in jobs.items():
        print(f"{nome:<28}{job.credor:<8}{resumo['primeira_rodada'][nome]:>10}{resumo['segunda_rodada'][nome]:>11}")
    print("-" * 57)
    print(f"{'total':<36}{resumo['transferidos_1']:>10}{resumo['transferidos_2']:>11}")
    print()
    print(f"credores: {resumo['credores']} | jobs: {resumo['jobs']} | arquivos publicados: {resumo['arquivos_publicados']}")
    print(f"eventos no log de execucao: {resumo['eventos_log']} (so execucoes com transferencia)")
    print(f"avisos simulados: telegram={resumo['telegram']} e-mail={resumo['email']}")
    print(f"zip slip bloqueado: {resumo['zip_slip_bloqueado']} | temporarios restantes: {resumo['temporarios_restantes']}"
          f" | conexoes abertas: {resumo['conexoes_abertas']}")
    print(f"duracao: {resumo['duracao_s']}s")
    print(f"pasta da demo: {resumo['pasta']}")
