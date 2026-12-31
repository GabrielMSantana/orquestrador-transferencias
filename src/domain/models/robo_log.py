"""Modelo de log de execucao dos robos."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass
class RoboLog:
    """Guarda os dados que serao salvos no banco de logs.

    Campos:
        id_execucao: identificador unico da execucao.
        robo_nome: nome amigavel do robo.
        script_nome: nome do script executado.
        evento_tipo: tipo do evento, como INICIO, FIM ou ERRO.
        status: status do evento, como INICIADO, SUCESSO ou ERRO.
        mensagem: texto simples explicando o evento.
        arquivos: nomes dos arquivos, separados por ponto e virgula.
        caminhos_origem: pastas de origem, separadas por ponto e virgula.
        caminhos_destino: pastas de destino, separadas por ponto e virgula.
        detalhes_json: detalhes extras em formato JSON.
        data_inicio: horario em que a execucao iniciou.
        data_fim: horario em que a execucao terminou.
        duracao_segundos: tempo total da execucao.
        hostname: nome da maquina que executou.
        usuario_windows: usuario do Windows que executou.
        pid: identificador do processo.
    """

    id_execucao: UUID
    robo_nome: str
    script_nome: str
    evento_tipo: str
    status: str
    mensagem: str | None = None
    arquivos: str | None = None
    caminhos_origem: str | None = None
    caminhos_destino: str | None = None
    detalhes_json: str | None = None
    data_inicio: datetime | None = None
    data_fim: datetime | None = None
    duracao_segundos: float | None = None
    hostname: str | None = None
    usuario_windows: str | None = None
    pid: int | None = None
