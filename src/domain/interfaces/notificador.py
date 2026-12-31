from typing import Protocol


class Notificador(Protocol):
    """
    Avisa a operacao que um arquivo chegou

    Implementacoes: TelegramNotificador, EmailNotificador (producao) e
    NotificadorConsole (demo e testes).
    """

    def enviar(self, assunto: str, mensagem: str) -> bool:
        """envia o aviso e devolve True se deu certo"""
