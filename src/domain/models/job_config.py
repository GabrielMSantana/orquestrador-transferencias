"""Modelo com as configuracoes de um job."""

from dataclasses import dataclass, field
from re import Pattern


@dataclass
class JobConfig:
    """Guarda as configuracoes necessarias para executar um job.

    Campos:
        nome: nome do job.
        id_cedente: codigo usado para buscar credenciais no banco.
        origem: pasta de origem dos arquivos.
        destino: pasta de destino dos arquivos.
        extensao: extensao esperada, como ".csv", ".txt" ou ".zip".
        padroes_nome: lista de padroes aceitos para os nomes dos arquivos.
        servidor_destino: servidor onde o arquivo sera salvo ("carga", "automacao" ou "relatorios").
        tipo_origem: tipo da origem dos arquivos, como "sftp", "ftp" ou "smb".
        banco: banco usado para buscar as credenciais (padrao: DB_NAME do .env).
        usar_origem_banco: usa o campo ORIGEM_CARGA do banco como origem.
        usar_destino_banco: usa o campo DESTINO_CARGA do banco como destino.
        usa_chave_privada: indica se a conexao SFTP usa chave privada.
        extrair_zip: indica se arquivos ZIP devem ser extraidos.
        remover_zip: remove o ZIP depois da extracao.
        converter_csv: indica se CSVs devem ser convertidos para UTF-8 com virgula.
        regravar_como_excel: regrava o arquivo simulando o salvar como do Excel.
        mover_restantes_para_ok: move arquivos fora do padrao para uma pasta ok.
        destino_ok: pasta usada para mover arquivos fora do padrao.
        selecionar_mais_recente_do_dia: usa somente o arquivo mais recente do dia.
        verificar_por_prefixo: evita reprocessar pelo nome sem extensao.
        verificar_existencia_exata: evita sobrescrever se o caminho final ja existe.
        origens_alternativas: lista de origens adicionais para busca.
        mover_ftp_para: pasta FTP para mover o arquivo apos copiar.
        nomes_obrigatorios: partes de nome que o arquivo precisa conter.
        processamento_especial: marca fluxos que precisam de migracao especifica.
    """

    nome: str
    id_cedente: int
    origem: str
    destino: str
    extensao: str
    padroes_nome: list[Pattern]
    servidor_destino: str
    tipo_origem: str
    banco: str | None = None
    usar_origem_banco: bool = False
    usar_destino_banco: bool = False
    usa_chave_privada: bool = False
    extrair_zip: bool = False
    remover_zip: bool = True
    converter_csv: bool = False
    regravar_como_excel: bool = False
    mover_restantes_para_ok: bool = False
    destino_ok: str | None = None
    selecionar_mais_recente_do_dia: bool = False
    verificar_por_prefixo: bool = True
    verificar_existencia_exata: bool = False
    origens_alternativas: list[str] = field(default_factory=list)
    mover_ftp_para: str | None = None
    nomes_obrigatorios: list[str] = field(default_factory=list)
    processamento_especial: str | None = None
