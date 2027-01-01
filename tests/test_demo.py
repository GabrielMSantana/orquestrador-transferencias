from src.demo import VARIAVEIS_DEMO, executar_demo


def test_demo_completa(tmp_path, monkeypatch):
    # a demo escreve no os.environ; o monkeypatch devolve tudo como estava no fim
    for chave in [*VARIAVEIS_DEMO, "DIRETORIO_DRIVE_INDICADORES"]:
        monkeypatch.setenv(chave, "")

    resumo = executar_demo(pasta=str(tmp_path / "demo"))

    assert resumo["jobs"] == 23
    assert resumo["credores"] == 9
    assert resumo["transferidos_1"] > 0
    assert resumo["transferidos_2"] == 0
    assert resumo["zip_slip_bloqueado"]
    assert resumo["temporarios_restantes"] == 0
    assert resumo["conexoes_abertas"] == 0
    assert not (tmp_path / "demo").exists()  # a demo limpa a pasta no fim
