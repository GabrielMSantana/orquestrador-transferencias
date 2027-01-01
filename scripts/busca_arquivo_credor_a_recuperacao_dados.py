"""Entrada do job credor_a_recuperacao_dados (usada pelo Agendador de Tarefas do Windows)."""

from src.runners.cli import rodar_job

if __name__ == "__main__":
    rodar_job("credor_a_recuperacao_dados")
