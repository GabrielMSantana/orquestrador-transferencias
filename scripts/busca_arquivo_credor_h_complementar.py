"""Entrada do job credor_h_complementar (usada pelo Agendador de Tarefas do Windows)."""

from src.runners.cli import rodar_job

if __name__ == "__main__":
    rodar_job("credor_h_complementar")
