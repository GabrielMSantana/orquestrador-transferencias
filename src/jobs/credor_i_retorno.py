"""Postagem dos arquivos de retorno do credor I gerados pelo discador.

Fluxo SFTP -> SFTP: o discador exporta os retornos (acionamentos, telefones e
enderecos) com nomes variados; o robo normaliza o nome para o padrao que o
credor I exige, guarda um backup na rede (separado por carteira e mes) e
posta no SFTP do credor, conferindo o tamanho depois.
"""

import os
import re
import shutil
from datetime import date
from time import sleep

from src.application.services.transfer_service import gravar_atomico
from src.domain.interfaces.infraestrutura import Infraestrutura
from src.domain.interfaces.remote_file_client import RemoteFileClient
from src.domain.interfaces.storage_client import StorageClient
from src.infrastructure.config.env import obter_variavel
from src.jobs.cedentes import ID_CREDOR_I, ID_DISCADOR
from src.shared.caminhos import montar_caminho_remoto, montar_caminho_smb, pasta_do_caminho
from src.shared.log_config import obter_logger
from src.shared.transfer_log import criar_item_transferencia

log = obter_logger(__name__)

TAMANHO_BUFFER = 1024 * 1024 * 8
PREFIXO_SEGMENTO = "ASSESSORIA_SEG"
PREFIXOS_ESPERADOS = (
    "ASSESSORIA_ACIONAMENTOS",
    "ASSESSORIA_PHONE",
    "ASSESSORIA_ADRESS",
    "ASSESSORIA_ADDRESS",
    "ASSESSORIA_SEG_ACIONAMENTOS",
    "ASSESSORIA_SEG_PHONE",
    "ASSESSORIA_SEG_ADRESS",
    "ASSESSORIA_SEG_ADDRESS",
)
PADRAO_ARQUIVO_RETORNO = re.compile(
    r"^(?P<data>\d{8})_(?P<hora>\d{6})_(?P<nome>.+)$",
    re.IGNORECASE,
)
NOMES_MESES = {
    "01": "Jan",
    "02": "Fev",
    "03": "Março",
    "04": "Abril",
    "05": "Maio",
    "06": "Junho",
    "07": "Julho",
    "08": "Agosto",
    "09": "Setembro",
    "10": "Outubro",
    "11": "Novembro",
    "12": "Dezembro",
}


def executar_retorno_credor_i(infra: Infraestrutura | None = None) -> list[dict]:
    """Copia retornos do discador, salva backup e posta no SFTP do credor I."""
    infra = infra or _infra_producao()
    origem_sftp = infra.criar_cliente_remoto("sftp", infra.obter_credencial(ID_DISCADOR), usa_chave_privada=None)
    destino_sftp = infra.criar_cliente_remoto("sftp", infra.obter_credencial(ID_CREDOR_I), usa_chave_privada=None)
    servidor_backup = infra.criar_storage("automacao")

    pasta_origem = obter_variavel("ORIGEM_RETORNO_DISCADOR", padrao="/Exportacao")
    pasta_destino = obter_variavel("DESTINO_RETORNO_CREDOR_I", padrao="/Remessa/RETORNO")
    pasta_backup = obter_variavel("BACKUP_RETORNO_CREDOR_I")
    data_referencia = _obter_data_referencia()

    try:
        servidor_backup.criar_pasta(pasta_backup)
        arquivos = origem_sftp.listar_arquivos(pasta_origem)
        arquivos_processados = []

        for arquivo_origem in arquivos:
            nome_destino = normalizar_nome_retorno(arquivo_origem, data_referencia)
            if not nome_destino:
                continue

            caminho_origem = montar_caminho_remoto(pasta_origem, arquivo_origem)
            caminho_backup = montar_caminho_backup(pasta_backup, nome_destino)
            caminho_destino = montar_caminho_remoto(pasta_destino, nome_destino)

            _aguardar_arquivo_estavel(origem_sftp, caminho_origem)
            tamanho_origem = origem_sftp.stat(caminho_origem).st_size
            backup_atualizado = _smb_possui_arquivo(servidor_backup, caminho_backup, tamanho_origem)
            destino_atualizado = _sftp_possui_arquivo(destino_sftp, caminho_destino, tamanho_origem)

            if backup_atualizado and destino_atualizado:
                log.info(f"Arquivo ja processado no backup e SFTP destino: {nome_destino}")
                continue

            if not backup_atualizado:
                servidor_backup.criar_pasta(pasta_do_caminho(caminho_backup))
                _copiar_sftp_para_smb(origem_sftp, caminho_origem, servidor_backup, caminho_backup)

            if not destino_atualizado:
                _copiar_sftp_para_sftp(origem_sftp, caminho_origem, destino_sftp, caminho_destino)
                _validar_tamanho_destino(origem_sftp, caminho_origem, destino_sftp, caminho_destino)

            observacao = "Nome ajustado automaticamente." if arquivo_origem != nome_destino else None
            arquivos_processados.append(
                criar_item_transferencia(
                    arquivo=nome_destino,
                    origem=caminho_origem,
                    destino=caminho_destino,
                    observacao=_montar_observacao(observacao, caminho_backup),
                )
            )
            log.info(f"Arquivo enviado: {arquivo_origem} -> {nome_destino}")

        if not arquivos_processados:
            log.info("Nenhum arquivo de retorno do credor I encontrado para envio.")

        return arquivos_processados
    finally:
        origem_sftp.fechar()
        destino_sftp.fechar()


def normalizar_nome_retorno(nome_arquivo: str, data_referencia: str | None = None) -> str | None:
    """Retorna o nome canonico esperado pelo credor I para a data informada.

    Ex.: 20260115_093000_ASSESSORIA_ACIONAMENTOS_v2_final.txt
         -> 20260115_093000_ASSESSORIA_ACIONAMENTOS_1_in.txt
    """
    nome_base, extensao = os.path.splitext(nome_arquivo)
    arquivo_retorno = PADRAO_ARQUIVO_RETORNO.match(nome_base)

    if not arquivo_retorno:
        return None

    if data_referencia and arquivo_retorno.group("data") != data_referencia:
        return None

    data_arquivo = arquivo_retorno.group("data")
    hora_arquivo = arquivo_retorno.group("hora")
    nome_retorno_upper = arquivo_retorno.group("nome").upper()

    for prefixo in PREFIXOS_ESPERADOS:
        if nome_retorno_upper.startswith(prefixo):
            return f"{data_arquivo}_{hora_arquivo}_{prefixo}_1_in{extensao}"

    return None


def montar_caminho_backup(pasta_backup: str, nome_arquivo: str) -> str:
    """Monta o caminho do backup separando carteira principal, segmento e mes."""
    nome_base, _ = os.path.splitext(nome_arquivo)
    arquivo_retorno = PADRAO_ARQUIVO_RETORNO.match(nome_base)

    if not arquivo_retorno:
        raise ValueError(f"Nome de retorno fora do padrao esperado: {nome_arquivo}")

    nome_retorno_upper = arquivo_retorno.group("nome").upper()
    mes = _obter_nome_mes(arquivo_retorno.group("data"))
    eh_segmento = nome_retorno_upper.startswith(PREFIXO_SEGMENTO)

    pasta_cliente = "Credor I Segmento" if eh_segmento else "Credor I"
    pasta_mes = f"{mes} Segmento" if eh_segmento else mes
    pasta_destino = montar_caminho_smb(pasta_backup, pasta_cliente, pasta_mes)

    return montar_caminho_smb(pasta_destino, nome_arquivo)


def _obter_nome_mes(data_arquivo: str) -> str:
    """Retorna o nome da pasta do mes a partir de uma data AAAAMMDD."""
    mes = data_arquivo[4:6]
    if mes not in NOMES_MESES:
        raise ValueError(f"Mes invalido no nome do arquivo: {data_arquivo}")
    return NOMES_MESES[mes]


def _obter_data_referencia() -> str:
    """Busca a data do arquivo no formato AAAAMMDD (padrao: hoje)."""
    data_configurada = obter_variavel(
        "RETORNO_CREDOR_I_DATA_REFERENCIA",
        obrigatoria=False,
    )

    if data_configurada:
        data_configurada = data_configurada.strip()
        if not re.fullmatch(r"\d{8}", data_configurada):
            raise ValueError("RETORNO_CREDOR_I_DATA_REFERENCIA deve estar no formato AAAAMMDD.")
        return data_configurada

    return date.today().strftime("%Y%m%d")


def _aguardar_arquivo_estavel(cliente_sftp: RemoteFileClient, caminho_origem: str) -> None:
    """Evita copiar arquivo ainda em escrita no SFTP origem."""
    segundos = float(obter_variavel("SEGUNDOS_ESPERA_ARQUIVO_ESTAVEL", obrigatoria=False, padrao="2"))
    tamanho_inicial = cliente_sftp.stat(caminho_origem).st_size
    sleep(segundos)
    tamanho_final = cliente_sftp.stat(caminho_origem).st_size

    if tamanho_inicial != tamanho_final:
        raise RuntimeError(f"Arquivo ainda em escrita no SFTP origem: {caminho_origem}")


def _copiar_sftp_para_smb(
    origem_sftp: RemoteFileClient,
    caminho_origem: str,
    servidor_backup: StorageClient,
    caminho_backup: str,
) -> None:
    """Copia o arquivo da origem SFTP para o backup na rede."""
    with origem_sftp.abrir_arquivo(caminho_origem, "rb") as origem:
        with gravar_atomico(servidor_backup, caminho_backup) as destino:
            shutil.copyfileobj(origem, destino, length=TAMANHO_BUFFER)


def _smb_possui_arquivo(servidor_backup: StorageClient, caminho_backup: str, tamanho_origem: int) -> bool:
    """Confere se o backup ja existe com o mesmo tamanho."""
    if not servidor_backup.existe(caminho_backup):
        return False

    try:
        with servidor_backup.abrir_arquivo(caminho_backup, "rb") as arquivo_backup:
            arquivo_backup.seek(0, os.SEEK_END)
            return arquivo_backup.tell() == tamanho_origem
    except OSError:
        return False


def _sftp_possui_arquivo(destino_sftp: RemoteFileClient, caminho_destino: str, tamanho_origem: int) -> bool:
    """Confere se o SFTP destino ja possui o arquivo com o mesmo tamanho."""
    try:
        return destino_sftp.stat(caminho_destino).st_size == tamanho_origem
    except OSError:
        return False


def _copiar_sftp_para_sftp(
    origem_sftp: RemoteFileClient,
    caminho_origem: str,
    destino_sftp: RemoteFileClient,
    caminho_destino: str,
) -> None:
    """Copia o arquivo da origem SFTP para o SFTP do credor I."""
    with origem_sftp.abrir_arquivo(caminho_origem, "rb") as origem:
        with destino_sftp.abrir_arquivo(caminho_destino, "wb") as destino:
            shutil.copyfileobj(origem, destino, length=TAMANHO_BUFFER)
            destino.flush()


def _validar_tamanho_destino(
    origem_sftp: RemoteFileClient,
    caminho_origem: str,
    destino_sftp: RemoteFileClient,
    caminho_destino: str,
) -> None:
    """Confirma se o arquivo postado ficou com o mesmo tamanho da origem."""
    tamanho_origem = origem_sftp.stat(caminho_origem).st_size
    tamanho_destino = destino_sftp.stat(caminho_destino).st_size

    if tamanho_origem != tamanho_destino:
        raise RuntimeError(
            f"Tamanho divergente apos postagem: {caminho_destino} "
            f"(origem={tamanho_origem}, destino={tamanho_destino})"
        )


def _montar_observacao(observacao: str | None, caminho_backup: str) -> str:
    """Monta a observacao registrada no log."""
    partes = [f"Backup salvo em {caminho_backup}."]
    if observacao:
        partes.insert(0, observacao)
    return " ".join(partes)


def _infra_producao() -> Infraestrutura:
    from src.infrastructure.fabrica import InfraestruturaProducao

    return InfraestruturaProducao()
