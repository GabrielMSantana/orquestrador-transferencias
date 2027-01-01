import io
import os

import pytest

from src.application.services.transfer_service import copiar_remoto_para_smb, gravar_atomico
from src.runners.cli import rodar_job

DESTINO = r"\\srv\p\remessa.csv"


class OrigemQueCai(io.BytesIO):
    """Entrega o primeiro bloco e perde a conexao no segundo."""

    def __init__(self):
        super().__init__(b"metade do arquivo")
        self.leituras = 0

    def read(self, *args):
        self.leituras += 1
        if self.leituras > 1:
            raise OSError("conexao perdida")
        return super().read(*args)


class ClienteQueCai:
    def abrir_arquivo(self, caminho, modo="rb"):
        return OrigemQueCai()


def test_queda_no_meio_nao_deixa_arquivo_nem_temporario(storage):
    storage.criar_pasta(r"\\srv\p")

    with pytest.raises(OSError):
        copiar_remoto_para_smb(ClienteQueCai(), "/remessa.csv", storage, DESTINO)

    assert storage.listar_arquivos(r"\\srv\p") == []


def test_erro_na_troca_preserva_o_arquivo_que_ja_existia(storage):
    storage.criar_pasta(r"\\srv\p")
    with gravar_atomico(storage, DESTINO) as arquivo:
        arquivo.write(b"versao boa")

    with pytest.raises(RuntimeError):
        with gravar_atomico(storage, DESTINO) as arquivo:
            arquivo.write(b"versao pela metade")
            raise RuntimeError("falhou")

    with storage.abrir_arquivo(DESTINO) as arquivo:
        assert arquivo.read() == b"versao boa"


def test_nome_final_so_aparece_no_fim(storage):
    storage.criar_pasta(r"\\srv\p")
    with gravar_atomico(storage, DESTINO) as arquivo:
        arquivo.write(b"x")
        assert not storage.existe(DESTINO)
    assert storage.existe(DESTINO)


def test_rodada_seguinte_busca_de_novo_o_arquivo_que_falhou(dia, monkeypatch):
    from src.infrastructure.local.pasta_local import PastaLocalRemoteClient

    with monkeypatch.context() as m:
        m.setattr(PastaLocalRemoteClient, "abrir_arquivo", lambda *a, **k: OrigemQueCai())
        with pytest.raises(OSError):
            rodar_job("credor_a", dia, arquivo_log=False)

    assert list(dia.pasta_rede(os.environ["DESTINO_CREDOR_A"]).iterdir()) == []
    assert len(rodar_job("credor_a", dia, arquivo_log=False)) == 6
