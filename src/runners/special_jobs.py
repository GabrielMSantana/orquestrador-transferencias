"""Runners para jobs que possuem regras especificas.

Cada funcao recebe a infraestrutura (producao, por padrao, ou local na demo e
nos testes) e devolve a lista de arquivos transferidos, que vai para o log.
"""

import fnmatch
import io
import os
import re
import shutil
import zipfile
from datetime import date, datetime, timedelta
from time import sleep

from paramiko.ssh_exception import SSHException

from src.application.services.csv_service import converter_csv_smb_para_utf8_virgula
from src.application.services.excel_service import converter_xlsx_para_csv
from src.application.services.manifesto_service import (
    calcular_sha256,
    carregar_manifesto,
    gerar_assinatura_remota,
    gerar_nome_com_timestamp,
    nome_arquivo_contem_data,
    registrar_manifesto,
)
from src.application.services.transfer_service import gravar_atomico, mover_restantes_por_padrao
from src.domain.interfaces.infraestrutura import Infraestrutura
from src.domain.interfaces.remote_file_client import RemoteFileClient
from src.domain.interfaces.storage_client import StorageClient
from src.infrastructure.config.env import obter_variavel
from src.infrastructure.config.settings import resolver_destino_execucao
from src.jobs.cedentes import ID_CREDOR_B, ID_CREDOR_C, ID_CREDOR_D, ID_CREDOR_E
from src.shared.caminhos import (
    montar_caminho_remoto,
    montar_caminho_smb,
    nome_arquivo_do_caminho,
    nome_seguro,
    pasta_do_caminho,
)
from src.shared.log_config import obter_logger
from src.shared.transfer_log import criar_item_transferencia

log = obter_logger(__name__)

NOME_ARQUIVO_CONTROLE_MANIFESTO = ".manifesto_processados.jsonl"
TAMANHO_BUFFER_TRANSFERENCIA = 32 * 1024 * 1024
MAX_TENTATIVAS_TRANSFERENCIA = 5
MAX_TENTATIVAS_ARQUIVO_BLOQUEADO = 5
SEGUNDOS_ESPERA_ARQUIVO_BLOQUEADO = 10


def _infra(infra: Infraestrutura | None) -> Infraestrutura:
    if infra is not None:
        return infra
    from src.infrastructure.fabrica import InfraestruturaProducao

    return InfraestruturaProducao()


# --------------------------------------------------------------------------
# Credor B (FTP)
# --------------------------------------------------------------------------

def executar_credor_b_pix(infra: Infraestrutura | None = None) -> list[dict]:
    """Busca os arquivos de pagamentos Pix do dia e move os lidos para PIX/ no FTP."""
    infra = _infra(infra)
    arquivos_processados = []
    credencial = infra.obter_credencial(ID_CREDOR_B)
    origem_busca = credencial.origem_carga
    destino_busca = resolver_destino_execucao(obter_variavel("DESTINO_CREDOR_B_PIX"), "credor_b_pix")
    dia_referencia = date.today().strftime("%Y%m%d")

    ftp = infra.criar_cliente_remoto("ftp", credencial)
    smb = infra.criar_storage("carga")

    try:
        arquivos = ftp.listar_arquivos(origem_busca, ".txt", dia_referencia=dia_referencia)
        arquivos_logados = _listar_arquivos_banco_logs(infra, "credor_b_pix")
        for arquivo in arquivos:
            if "PAGAMENTOS_PIX" not in arquivo:
                continue
            origem = montar_caminho_remoto(origem_busca, arquivo)
            destino = montar_caminho_smb(destino_busca, arquivo)
            if smb.existe(destino) or arquivo.lower() in arquivos_logados:
                log.info(f"Arquivo ja processado: {arquivo}")
                continue
            _copiar_ftp_para_smb(ftp, origem, smb, destino)
            ftp.mover_arquivo(origem, montar_caminho_remoto(origem_busca, "PIX", arquivo))
            arquivos_processados.append(criar_item_transferencia(arquivo, origem, destino))
    finally:
        ftp.fechar()

    return arquivos_processados


def executar_credor_b_retirada(infra: Infraestrutura | None = None) -> list[dict]:
    """Busca o arquivo de retirada do dia (na raiz ou, se nao houver, em Carga/)."""
    infra = _infra(infra)
    arquivos_processados = []
    credencial = infra.obter_credencial(ID_CREDOR_B)
    origem_base = credencial.origem_carga
    destino_busca = resolver_destino_execucao(
        obter_variavel("DESTINO_CREDOR_B_RETIRADA"),
        "credor_b_retirada",
    )
    dia_referencia = date.today().strftime("%Y%m%d")

    ftp = infra.criar_cliente_remoto("ftp", credencial)
    smb = infra.criar_storage("automacao")

    try:
        arquivos_logados = _listar_arquivos_banco_logs(infra, "credor_b_retirada")
        origem_arquivo = origem_base
        arquivos = ftp.listar_arquivos(origem_arquivo, ".txt", dia_referencia=dia_referencia)
        if not arquivos:
            origem_arquivo = montar_caminho_remoto(origem_base, "Carga")
            arquivos = ftp.listar_arquivos(origem_arquivo, ".txt", dia_referencia=dia_referencia)

        for arquivo in arquivos:
            if "RET_DISTRIBUICAO" not in arquivo:
                continue
            origem = montar_caminho_remoto(origem_arquivo, arquivo)
            destino = montar_caminho_smb(destino_busca, arquivo)
            if smb.existe(destino) or arquivo.lower() in arquivos_logados:
                log.info(f"Arquivo ja processado: {arquivo}")
                continue
            _copiar_ftp_para_smb(ftp, origem, smb, destino)
            arquivos_processados.append(criar_item_transferencia(arquivo, origem, destino))
    finally:
        ftp.fechar()

    return arquivos_processados


def padroes_batimento(referencia: date) -> list[re.Pattern]:
    """Padroes dos arquivos de batimento do mes de referencia.

    O credor publica a data no nome em dois formatos: AAAAMMDD ou DDMMAAAA.
    """
    mes_referencia = referencia.strftime("%Y%m")
    ano_referencia = mes_referencia[:4]
    mes_numero = mes_referencia[4:6]
    data = fr"(?:{mes_referencia}\d{{2}}|\d{{2}}{mes_numero}{ano_referencia})"
    return [
        re.compile(fr"^BAT_ACORDO_PGTO_{data}.*\.txt$"),
        re.compile(fr"^BAT_ACORDO_{data}.*\.txt$"),
        re.compile(fr"^BAT_CONTRATOS_{data}.*\.txt$"),
    ]


def executar_credor_b_batimento(infra: Infraestrutura | None = None) -> list[dict]:
    """Busca os arquivos de batimento do mes em duas pastas do FTP e avisa no Telegram."""
    infra = _infra(infra)
    nomes_copiados = []
    credencial = infra.obter_credencial(ID_CREDOR_B)
    destino_busca = resolver_destino_execucao(
        obter_variavel("DESTINO_CREDOR_B_BATIMENTO"),
        "credor_b_batimento",
    )
    origens = [
        obter_variavel("ORIGEM_CREDOR_B_BATIMENTO", obrigatoria=False),
        obter_variavel("ORIGEM_CREDOR_B_BATIMENTO_2", obrigatoria=False),
    ]

    referencia = date.today() - timedelta(days=1)
    mes_referencia = referencia.strftime("%Y%m")
    padroes = padroes_batimento(referencia)

    ftp = infra.criar_cliente_remoto("ftp", credencial)
    smb = infra.criar_storage("carga")

    try:
        # nome -> pasta onde foi encontrado (o primeiro que aparecer vale)
        arquivos: dict[str, str] = {}
        for origem in origens:
            if not origem:
                continue
            for arquivo in ftp.listar_arquivos_mes(
                origem,
                ".txt",
                mes_referencia=mes_referencia,
                nome_esperado=padroes,
            ):
                arquivos.setdefault(arquivo, origem)

        if not arquivos:
            log.info("Nenhum arquivo .txt encontrado para o periodo.")
            return []

        destino_ok = montar_caminho_smb(destino_busca, "ok")
        processados = smb.listar_arquivos(destino_busca) + smb.listar_arquivos(destino_ok)
        processados.extend(_listar_arquivos_banco_logs(infra, "credor_b_batimento"))

        for arquivo, pasta_origem in arquivos.items():
            prefixo = os.path.splitext(arquivo)[0]
            if any(item.lower().startswith(prefixo.lower()) for item in processados):
                log.info(f"Arquivo ja processado: {prefixo}")
                continue
            origem = montar_caminho_remoto(pasta_origem, arquivo)
            destino = montar_caminho_smb(destino_busca, arquivo)
            _copiar_ftp_para_smb(ftp, origem, smb, destino)
            nomes_copiados.append(criar_item_transferencia(arquivo, origem, destino))

        if nomes_copiados:
            msg = "\n".join(
                f"Arquivo:\n{item['arquivo']}\n Esta no FTP\n" for item in nomes_copiados
            )
            infra.notificador_telegram.enviar("Arquivo(s) de batimento do credor B:", msg)
    finally:
        ftp.fechar()

    return nomes_copiados


def executar_credor_b_indicadores(infra: Infraestrutura | None = None) -> list[dict]:
    """Busca a planilha de indicadores, copia para o drive do planejamento e avisa por e-mail."""
    infra = _infra(infra)
    arquivos_processados = []
    credencial = infra.obter_credencial(ID_CREDOR_B)
    origem_busca = credencial.origem_carga
    destino_busca = resolver_destino_execucao(
        obter_variavel("DESTINO_CREDOR_B_INDICADORES"),
        "credor_b_indicadores",
    )
    destino_drive = obter_variavel("DIRETORIO_DRIVE_INDICADORES", obrigatoria=False)
    data_email = date.today().strftime("%d/%m")

    ftp = infra.criar_cliente_remoto("ftp", credencial)
    smb = infra.criar_storage("carga")

    try:
        arquivos = ftp.listar_arquivos(origem_busca, ".xlsx")
        arquivos_logados = _listar_arquivos_banco_logs(infra, "credor_b_indicadores")
        for arquivo in arquivos:
            if "INDICADORES_CICLO_1_Oficial" not in arquivo:
                continue
            origem = montar_caminho_remoto(origem_busca, arquivo)
            destino = montar_caminho_smb(destino_busca, arquivo)
            if smb.existe(destino) or arquivo.lower() in arquivos_logados:
                log.info(f"Arquivo ja processado: {arquivo}")
                continue
            _copiar_ftp_para_smb(ftp, origem, smb, destino)
            _enviar_drive_indicadores(smb, destino_drive, destino)
            ftp.mover_arquivo(origem, montar_caminho_remoto(origem_busca, "INDICADORES", arquivo))
            infra.notificador_email.enviar(
                f"Indicadores credor B | {data_email}",
                f"Arquivo {arquivo} disponibilizado na pasta de indicadores.",
            )
            arquivos_processados.append(criar_item_transferencia(arquivo, origem, destino))
    finally:
        ftp.fechar()

    return arquivos_processados


# --------------------------------------------------------------------------
# Credor D (SFTP, XLSX -> CSV)
# --------------------------------------------------------------------------

def gerar_nome_credor_d(data_movimentacao: datetime) -> str:
    """Gera o nome final do CSV do credor D."""
    return f"BOLETOS_GERADOS_ASSESSORIA_{data_movimentacao.strftime('%Y%m%d')}.csv"


def executar_credor_d(infra: Infraestrutura | None = None) -> list[dict]:
    """Busca a planilha de boletos gerados (D-2), converte para CSV e salva com nome padrao."""
    infra = _infra(infra)
    arquivos_processados = []
    credencial = infra.obter_credencial(ID_CREDOR_D)
    origem_busca = obter_variavel("ORIGEM_CREDOR_D").strip()
    destino_busca = resolver_destino_execucao(
        obter_variavel("DESTINO_CREDOR_D").strip(),
        "credor_d",
    )
    padrao = re.compile(r"^BOLETOS GERADOS ASSESSORIA.*\.xlsx$", re.IGNORECASE)

    sftp = infra.criar_cliente_remoto("sftp", credencial)
    smb = infra.criar_storage("automacao")

    try:
        arquivos = sftp.listar_arquivos_por_data_modificacao(origem_busca, ".xlsx", padrao)
        if not arquivos:
            log.info("Nenhum arquivo .xlsx com modificacao esperada encontrado.")
            return []

        arquivos_logados = _listar_arquivos_banco_logs(infra, "credor_d")
        for arquivo in sorted(arquivos, key=lambda item: (item["mtime"], item["nome"])):
            data_movimentacao = arquivo["modificado_em"]
            nome_destino = gerar_nome_credor_d(data_movimentacao)
            destino_arquivo = montar_caminho_smb(destino_busca, nome_destino)
            origem_remota = montar_caminho_remoto(origem_busca, arquivo["nome"])

            if (
                _credor_d_ja_transferido(smb, destino_busca, data_movimentacao)
                or arquivo["nome"].lower() in arquivos_logados
                or nome_destino.lower() in arquivos_logados
            ):
                log.info(f"[JA_TRANSFERIDO] Arquivo ja processado: {nome_destino}")
                continue

            with sftp.abrir_arquivo(origem_remota, "rb") as arquivo_remoto:
                conteudo_xlsx = arquivo_remoto.read()

            conteudo_csv = converter_xlsx_para_csv(conteudo_xlsx)
            _salvar_csv_no_destino(smb, destino_arquivo, conteudo_csv)
            arquivos_processados.append(
                criar_item_transferencia(
                    arquivo=arquivo["nome"],
                    origem=origem_remota,
                    destino=destino_arquivo,
                    observacao="XLSX convertido para CSV.",
                )
            )
            log.info(f"[OK] Arquivo convertido e salvo em: {destino_arquivo}")
    finally:
        sftp.fechar()

    return arquivos_processados


def _credor_d_ja_transferido(smb: StorageClient, destino_busca: str, data_movimentacao: datetime) -> bool:
    """Verifica se o CSV do dia ja esta no destino ou na pasta IMPORTADO."""
    nome_destino = gerar_nome_credor_d(data_movimentacao)
    caminhos = [
        montar_caminho_smb(destino_busca, nome_destino),
        montar_caminho_smb(destino_busca, "IMPORTADO", nome_destino),
    ]
    return any(smb.existe(caminho) for caminho in caminhos)


def _salvar_csv_no_destino(smb: StorageClient, destino_arquivo: str, conteudo_csv: bytes) -> None:
    """Salva o CSV de forma atomica, para a carga nunca ler um arquivo pela metade."""
    smb.criar_pasta(pasta_do_caminho(destino_arquivo))
    with gravar_atomico(smb, destino_arquivo) as arquivo_destino:
        arquivo_destino.write(conteudo_csv)


# --------------------------------------------------------------------------
# Credor C - relatorios de MIS (TXT dentro de ZIP)
# --------------------------------------------------------------------------

def executar_credor_c_mis(infra: Infraestrutura | None = None) -> list[dict]:
    """Extrai os TXT de carrinho abandonado e acionamentos para a pasta de MIS."""
    infra = _infra(infra)
    credencial = infra.obter_credencial(ID_CREDOR_C)
    origem_base = obter_variavel("ORIGEM_CREDOR_C_MIS").strip()
    destino_base = resolver_destino_execucao(
        obter_variavel("DESTINO_CREDOR_C_MIS").strip(),
        "credor_c_mis",
    )

    sftp = infra.criar_cliente_remoto("sftp", credencial)
    smb = infra.criar_storage("relatorios")

    try:
        arquivos_processados = []
        arquivos_processados.extend(
            _executar_credor_c_mis_tipo(
                infra=infra,
                sftp=sftp,
                smb=smb,
                origem=montar_caminho_remoto(origem_base, "Carrinho_Abandonado"),
                destino=montar_caminho_smb(destino_base, "CARRINHO_ABANDONADO"),
                descricao="Carrinho Abandonado",
            )
        )
        arquivos_processados.extend(
            _executar_credor_c_mis_tipo(
                infra=infra,
                sftp=sftp,
                smb=smb,
                origem=montar_caminho_remoto(origem_base, "Ocorrencias_dia_anterior"),
                destino=montar_caminho_smb(destino_base, "ACIONAMENTOS"),
                descricao="Acionamentos",
            )
        )
        return arquivos_processados
    finally:
        sftp.fechar()


def _executar_credor_c_mis_tipo(
    infra: Infraestrutura,
    sftp: RemoteFileClient,
    smb: StorageClient,
    origem: str,
    destino: str,
    descricao: str,
) -> list[dict]:
    """Processa uma pasta, extrai TXT dos ZIPs e salva no destino."""
    arquivos_processados = []
    smb.criar_pasta(destino)
    destino_importado = montar_caminho_smb(destino, "Importado")
    arquivos_existentes = _listar_nomes_txt_smb(smb, [destino, destino_importado])
    arquivos_existentes.update(
        arquivo for arquivo in _listar_arquivos_banco_logs(infra, "credor_c_mis") if arquivo.endswith(".txt")
    )
    arquivos = _listar_zips_do_dia(sftp, origem)

    if not arquivos:
        log.info(f"Nenhum ZIP encontrado para {descricao}.")
        return arquivos_processados

    for arquivo_zip in arquivos:
        origem_zip = montar_caminho_remoto(origem, arquivo_zip)
        arquivos_extraidos = _extrair_txt_zip_sftp_para_smb(
            sftp=sftp,
            smb=smb,
            origem_zip=origem_zip,
            destino=destino,
            arquivos_existentes=arquivos_existentes,
        )

        for destino_txt in arquivos_extraidos:
            arquivos_existentes.add(nome_arquivo_do_caminho(destino_txt).lower())
            arquivos_processados.append(
                criar_item_transferencia(
                    arquivo=nome_arquivo_do_caminho(destino_txt),
                    origem=origem_zip,
                    destino=destino_txt,
                    observacao=f"TXT extraido do ZIP: {arquivo_zip}",
                )
            )

    return arquivos_processados


def datas_validas_mis(hoje: date | None = None) -> list[str]:
    """Retorna datas aceitas no nome do arquivo.

    O fluxo aceita hoje e ontem porque a pasta de ocorrencias representa
    dados do dia anterior e pode ser processada na manha seguinte.
    """
    hoje = hoje or date.today()
    return [
        hoje.strftime("%Y%m%d"),
        (hoje - timedelta(days=1)).strftime("%Y%m%d"),
    ]


def _listar_zips_do_dia(sftp: RemoteFileClient, origem: str) -> list[str]:
    """Lista ZIPs que possuem a data de referencia no nome."""
    datas_validas = datas_validas_mis()
    arquivos = sftp.listar_arquivos(origem, ".zip")
    return sorted(
        arquivo
        for arquivo in arquivos
        if any(data in arquivo for data in datas_validas)
    )


def _listar_nomes_txt_smb(smb: StorageClient, pastas: list[str]) -> set[str]:
    """Lista nomes de TXT ja existentes no destino para evitar duplicidade exata."""
    existentes = set()
    for pasta in pastas:
        if not smb.existe(pasta):
            continue
        for nome in smb.listar_arquivos(pasta):
            if nome.lower().endswith(".txt"):
                existentes.add(nome.lower())
    return existentes


def _extrair_txt_zip_sftp_para_smb(
    sftp: RemoteFileClient,
    smb: StorageClient,
    origem_zip: str,
    destino: str,
    arquivos_existentes: set[str],
) -> list[str]:
    """Abre o ZIP no SFTP e grava apenas TXT que ainda nao existem no destino."""
    arquivos_extraidos = []

    with sftp.abrir_arquivo(origem_zip, "rb") as arquivo_remoto:
        conteudo_zip = arquivo_remoto.read()

    with zipfile.ZipFile(io.BytesIO(conteudo_zip)) as zip_ref:
        for nome_interno in zip_ref.namelist():
            if nome_interno.endswith("/") or not nome_interno.lower().endswith(".txt"):
                continue

            nome_txt = nome_seguro(nome_interno)
            if nome_txt.lower() in arquivos_existentes:
                log.info(f"TXT ja existe no destino: {nome_txt}")
                continue

            destino_txt = montar_caminho_smb(destino, nome_txt)
            with gravar_atomico(smb, destino_txt) as arquivo_destino:
                arquivo_destino.write(zip_ref.read(nome_interno))

            arquivos_extraidos.append(destino_txt)
            log.info(f"[OK] TXT extraido: {nome_txt}")

    return arquivos_extraidos


# --------------------------------------------------------------------------
# Credor E (SFTP com manifesto e SHA-256)
# --------------------------------------------------------------------------

def executar_credor_e(servidor_destino: str, infra: Infraestrutura | None = None) -> list[dict]:
    """Copia os CSVs do credor E usando manifesto de controle.

    O credor publica arquivos com o mesmo nome todos os dias, entao o controle
    e pela assinatura remota (nome + tamanho + mtime) e pelo SHA-256 gravado.

    Recebe:
        servidor_destino: "relatorios" ou "automacao" (o mesmo arquivo vai
            para as duas areas, cada uma com seu manifesto).
    """
    infra = _infra(infra)
    arquivos_processados = []
    nome_job = "credor_e" if servidor_destino == "relatorios" else "credor_e_automacao"
    credencial = infra.obter_credencial(ID_CREDOR_E)
    origem_busca = obter_variavel("ORIGEM_CREDOR_E").strip()
    destino_env = "DESTINO_CREDOR_E" if servidor_destino == "relatorios" else "DESTINO_CREDOR_E_AUTOMACAO"
    destino_busca = resolver_destino_execucao(obter_variavel(destino_env).strip(), nome_job)

    sftp = infra.criar_cliente_remoto("sftp", credencial)
    smb = infra.criar_storage(servidor_destino)

    try:
        arquivos = sorted(sftp.listar_arquivos(origem_busca, ".csv"))
        if not arquivos:
            log.info("Nenhum arquivo csv encontrado no diretorio remoto.")
            return []

        caminho_manifesto = montar_caminho_smb(destino_busca, NOME_ARQUIVO_CONTROLE_MANIFESTO)
        assinaturas_processadas, _, mtimes_processados = carregar_manifesto(smb, caminho_manifesto)
        arquivos_logados = _listar_arquivos_banco_logs(infra, nome_job)

        for arquivo in arquivos:
            nome_original = nome_arquivo_do_caminho(arquivo)
            origem_remota = montar_caminho_remoto(origem_busca, nome_original)
            info = sftp.stat(origem_remota)
            assinatura = gerar_assinatura_remota(nome_original, info.st_size, info.st_mtime)
            mtime_remoto = int(info.st_mtime)
            data_hora = datetime.fromtimestamp(mtime_remoto)
            nome_destino = nome_original

            if not nome_arquivo_contem_data(nome_original):
                nome_destino = gerar_nome_com_timestamp(nome_original, data_hora)

            if assinatura in assinaturas_processadas:
                log.info(f"Arquivo ja processado: {nome_original}")
                continue

            # O log guarda o nome gerado: o original se repete todo dia e bloquearia os proximos.
            # Se o manifesto de hoje tem outro horario para o arquivo, o credor republicou.
            republicado_hoje = mtimes_processados.get(nome_original, mtime_remoto) != mtime_remoto
            if nome_destino.lower() in arquivos_logados and not republicado_hoje:
                log.info(f"Arquivo ja registrado no banco: {nome_destino}")
                continue

            destinos_verificacao = [destino_busca, montar_caminho_smb(destino_busca, "importados")]
            caminho_existente = _localizar_arquivo_existente(smb, destinos_verificacao, nome_destino)
            destino_arquivo = caminho_existente or montar_caminho_smb(destino_busca, nome_destino)

            mtime_processado = mtimes_processados.get(nome_original)
            if caminho_existente and mtime_processado == mtime_remoto:
                log.info(f"[VALIDACAO] Mesmo horario no SFTP para {nome_original}")
                continue

            _mover_sftp_para_smb_em_blocos(sftp, origem_remota, smb, destino_arquivo)
            sha256 = calcular_sha256(smb, destino_arquivo)
            registrar_manifesto(smb, caminho_manifesto, assinatura, sha256, nome_original, nome_destino, mtime_remoto)
            assinaturas_processadas.add(assinatura)
            mtimes_processados[nome_original] = mtime_remoto
            arquivos_processados.append(
                criar_item_transferencia(
                    nome_destino,
                    origem_remota,
                    destino_arquivo,
                    observacao=f"original={nome_original} sha256={sha256}",
                )
            )
            log.info(f"[OK] Finalizado: {nome_original}")
    finally:
        sftp.fechar()

    return arquivos_processados


def _localizar_arquivo_existente(smb: StorageClient, pastas_destino: list[str], nome_arquivo: str) -> str | None:
    """Localiza arquivo ja existente em uma lista de pastas."""
    for pasta in pastas_destino:
        caminho = montar_caminho_smb(pasta, nome_arquivo)
        try:
            if smb.existe(caminho):
                return caminho
        except OSError as erro:
            log.warning(f"[AVISO] Nao foi possivel verificar {caminho}: {erro}")
    return None


def _mover_sftp_para_smb_em_blocos(sftp, origem: str, smb: StorageClient, destino: str) -> None:
    """Copia arquivo SFTP para o destino em blocos de 32 MB usando arquivo temporario.

    Se a conexao SSH cair no meio, apaga o temporario, reconecta e tenta de
    novo (ate 5 vezes). O arquivo final so aparece quando a copia termina.
    """
    tentativa = 0
    while tentativa < MAX_TENTATIVAS_TRANSFERENCIA:
        try:
            tamanho = sftp.stat(origem).st_size
            bytes_transferidos = 0
            with sftp.abrir_arquivo(origem, "rb") as remote_file:
                with gravar_atomico(smb, destino) as smb_file:
                    while True:
                        data = remote_file.read(TAMANHO_BUFFER_TRANSFERENCIA)
                        if not data:
                            break
                        smb_file.write(data)
                        bytes_transferidos += len(data)
                        progresso = (bytes_transferidos / tamanho) * 100 if tamanho else 100
                        log.debug(f"Progresso: {progresso:.2f}%")
            log.info("Transferencia concluida com sucesso!")
            return
        except SSHException as erro:
            tentativa += 1
            log.error(
                f"[ERRO] Conexao perdida ({erro}). "
                f"Tentando reconectar ({tentativa}/{MAX_TENTATIVAS_TRANSFERENCIA})..."
            )
            sftp.reconect()
            sleep(2)
    raise ConnectionError(f"Falha ao transferir {origem}.")


# --------------------------------------------------------------------------
# Credor H - carga diaria (rede -> rede)
# --------------------------------------------------------------------------

def executar_credor_h_carga(infra: Infraestrutura | None = None) -> list[dict]:
    """Copia a base diaria do credor H entre dois servidores de rede e converte o CSV."""
    infra = _infra(infra)
    arquivos_processados = []
    smb_origem = infra.criar_storage("carga")
    smb_destino = infra.criar_storage("automacao")

    origem_busca = obter_variavel("ORIGEM_CREDOR_H_CARGA")
    destino = resolver_destino_execucao(obter_variavel("DESTINO_CREDOR_H_CARGA"), "credor_h_carga")
    destino2 = resolver_destino_execucao(obter_variavel("DESTINO_CREDOR_H_CARGA_OK"), "credor_h_carga_ok")
    data_hoje = datetime.now().strftime("%Y%m%d")
    padroes_texto = [f"Base_diaria_para_integracao{data_hoje}.csv"]
    padroes_regex = [re.compile(fnmatch.translate(padrao)) for padrao in padroes_texto]
    arquivos = _buscar_smb_por_fnmatch(smb_origem, origem_busca, padroes_texto)

    if not arquivos:
        origem_busca = montar_caminho_smb(origem_busca, "ok")
        arquivos = _buscar_smb_por_fnmatch(smb_origem, origem_busca, padroes_texto)

    arquivos_logados = _listar_arquivos_banco_logs(infra, "credor_h_carga")
    for arquivo in arquivos:
        origem = montar_caminho_smb(origem_busca, arquivo)
        destino_arquivo = montar_caminho_smb(destino, arquivo)
        if smb_destino.existe(destino_arquivo) or arquivo.lower() in arquivos_logados:
            log.info(f"Arquivo ja existe no destino: {destino_arquivo}")
            continue
        _copiar_smb_para_smb(smb_origem, origem, smb_destino, destino_arquivo)
        converter_csv_smb_para_utf8_virgula(smb_destino, destino_arquivo)
        arquivos_processados.append(criar_item_transferencia(arquivo, origem, destino_arquivo))

    mover_restantes_por_padrao(smb_destino, destino, destino2, padroes_regex)
    return arquivos_processados


def _copiar_smb_para_smb(smb_origem: StorageClient, origem: str, smb_destino: StorageClient, destino: str) -> None:
    """Copia um arquivo entre pastas de rede com tentativas se estiver bloqueado."""
    for tentativa in range(1, MAX_TENTATIVAS_ARQUIVO_BLOQUEADO + 1):
        try:
            with smb_origem.abrir_arquivo(origem, "rb") as origem_file:
                with gravar_atomico(smb_destino, destino) as destino_file:
                    shutil.copyfileobj(origem_file, destino_file, length=4 * 1024 * 1024)
            return
        except OSError as erro:
            if not erro_arquivo_bloqueado(erro) or tentativa == MAX_TENTATIVAS_ARQUIVO_BLOQUEADO:
                raise
            log.warning(
                f"[ARQUIVO_BLOQUEADO] Tentativa {tentativa}/{MAX_TENTATIVAS_ARQUIVO_BLOQUEADO}. "
                f"Aguardando {SEGUNDOS_ESPERA_ARQUIVO_BLOQUEADO}s para copiar novamente: {origem}"
            )
            sleep(SEGUNDOS_ESPERA_ARQUIVO_BLOQUEADO)


def erro_arquivo_bloqueado(erro: Exception) -> bool:
    """Verifica se o erro indica arquivo em uso por outro processo (STATUS_SHARING_VIOLATION)."""
    mensagem = str(erro).lower()
    return "0xc0000043" in mensagem or "being used by another process" in mensagem


def _buscar_smb_por_fnmatch(smb: StorageClient, pasta: str, padroes: list[str]) -> list[str]:
    """Busca arquivos na rede por padroes fnmatch."""
    if not smb.existe(pasta):
        return []
    return [
        nome
        for nome in smb.listar_arquivos(pasta)
        if any(fnmatch.fnmatch(nome, padrao) for padrao in padroes)
    ]


# --------------------------------------------------------------------------
# Comum
# --------------------------------------------------------------------------

def _listar_arquivos_banco_logs(infra: Infraestrutura, robo_nome: str) -> set[str]:
    """Lista arquivos ja registrados no banco de logs como transferidos."""
    try:
        return infra.logs.listar_arquivos_transferidos(robo_nome)
    except Exception as erro:  # banco de log fora nao pode parar a transferencia
        log.warning(f"[AVISO_LOG] Nao foi possivel consultar arquivos ja logados: {erro}")
        return set()


def _copiar_ftp_para_smb(ftp: RemoteFileClient, origem: str, smb: StorageClient, destino: str) -> None:
    """Copia um arquivo FTP para o destino."""
    with ftp.abrir_arquivo(origem) as origem_file:
        conteudo = origem_file.read()
    with gravar_atomico(smb, destino) as destino_file:
        destino_file.write(conteudo)


def _enviar_drive_indicadores(smb: StorageClient, destino_drive: str | None, origem_servidor: str) -> None:
    """Copia a planilha para a pasta do drive compartilhado do planejamento."""
    try:
        if not destino_drive:
            log.warning("Drive nao configurado (DIRETORIO_DRIVE_INDICADORES).")
            return
        os.makedirs(destino_drive, exist_ok=True)
        destino_final = os.path.join(destino_drive, nome_arquivo_do_caminho(origem_servidor))
        with smb.abrir_arquivo(origem_servidor, "rb") as src:
            with open(destino_final, "wb") as dst:
                shutil.copyfileobj(src, dst)
    except OSError as erro:
        log.error(f"Erro ao enviar arquivo para o Drive: {erro}")
