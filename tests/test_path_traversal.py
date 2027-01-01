import io
import zipfile

import pytest

from src.application.services.zip_service import extrair_zip_smb
from src.infrastructure.local.pasta_local import CaminhoForaDaRaizError, PastaLocalRemoteClient
from src.shared.caminhos import nome_seguro


@pytest.mark.parametrize(
    "caminho",
    [
        r"\\srv\p\..\..\..\fora.txt",
        "../fora.txt",
        "/pasta/../../fora.txt",
    ],
)
def test_storage_local_bloqueia_caminho_fora_da_raiz(storage, caminho):
    with pytest.raises(CaminhoForaDaRaizError):
        storage.mapear(caminho)


def test_cliente_remoto_local_bloqueia_caminho_fora_da_raiz(tmp_path):
    cliente = PastaLocalRemoteClient(tmp_path / "credor")
    with pytest.raises(CaminhoForaDaRaizError):
        cliente.abrir_arquivo("/saida/../../../segredo.txt")


@pytest.mark.parametrize(
    "entrada, esperado",
    [
        ("dados.csv", "dados.csv"),
        ("pasta/sub/dados.csv", "dados.csv"),
        ("../../../dados.csv", "dados.csv"),
        ("..\\..\\dados.csv", "dados.csv"),
        ("/etc/dados.csv", "dados.csv"),
    ],
)
def test_nome_seguro_descarta_pastas_do_zip(entrada, esperado):
    assert nome_seguro(entrada) == esperado


@pytest.mark.parametrize("entrada", ["..", "pasta/..", "./"])
def test_nome_seguro_recusa_entrada_sem_nome(entrada):
    with pytest.raises(ValueError):
        nome_seguro(entrada)


def test_zip_slip_nao_escreve_fora_da_pasta_de_destino(storage):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zip_ref:
        zip_ref.writestr("normal.csv", "a,b\n1,2\n")
        zip_ref.writestr("../../../../fora.csv", "malicioso")
        zip_ref.writestr("subpasta/", "")
    destino = r"\\srv\automacao\credor"
    storage.criar_pasta(destino)
    with storage.abrir_arquivo(destino + r"\pacote.zip", "wb") as arquivo:
        arquivo.write(buffer.getvalue())

    extraidos = extrair_zip_smb(storage, destino + r"\pacote.zip", destino)

    assert extraidos == [destino + r"\normal.csv", destino + r"\fora.csv"]
    assert sorted(p.name for p in storage.raiz.rglob("*.csv")) == ["fora.csv", "normal.csv"]
    assert all(p.parent == storage.mapear(destino) for p in storage.raiz.rglob("*.csv"))
