"""Ponto de entrada.

    python main.py demo                  # roda os 23 jobs em pastas locais (sem rede e sem banco)
    python main.py demo --manter         # mantem a pasta da demo para inspecionar
    python main.py listar                # lista os jobs
    python main.py executar credor_a     # producao: roda um job (precisa do .env)
"""

import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Orquestrador de transferencias de arquivos com credores")
    sub = parser.add_subparsers(dest="comando", required=True)

    demo = sub.add_parser("demo", help="roda todos os jobs com servidores falsos em pastas locais")
    demo.add_argument("--pasta", help="pasta da demo (padrao: pasta temporaria)")
    demo.add_argument("--manter", action="store_true", help="nao apaga a pasta da demo no fim")
    demo.add_argument("-v", "--verboso", action="store_true", help="mostra o log de cada job")

    sub.add_parser("listar", help="lista os jobs registrados")

    executar = sub.add_parser("executar", help="executa um job em producao")
    executar.add_argument("job")

    args = parser.parse_args()

    if args.comando == "demo":
        from src.demo import executar_demo

        resumo = executar_demo(pasta=args.pasta, manter=args.manter, verboso=args.verboso)
        ok = (
            resumo["transferidos_1"] > 0
            and resumo["transferidos_2"] == 0
            and resumo["zip_slip_bloqueado"]
            and resumo["temporarios_restantes"] == 0
            and resumo["conexoes_abertas"] == 0
        )
        return 0 if ok else 1

    from src.jobs.registro import JOBS

    if args.comando == "listar":
        for nome, job in JOBS.items():
            print(f"{nome:<28} credor {job.credor}  {job.descricao}")
        return 0

    from src.runners.cli import rodar_job

    rodar_job(args.job)
    return 0


if __name__ == "__main__":
    sys.exit(main())
