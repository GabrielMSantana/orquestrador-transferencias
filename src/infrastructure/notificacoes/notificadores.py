"""Notificadores: Telegram e e-mail (producao) e console (demo e testes)."""

import smtplib
from email.message import EmailMessage

import requests

from src.shared.log_config import obter_logger

log = obter_logger(__name__)


class TelegramNotificador:
    """Envia uma mensagem para um chat do Telegram via Bot API."""

    def __init__(self, token: str | None, chat_id: str | None):
        self.token = token
        self.chat_id = chat_id

    def enviar(self, assunto: str, mensagem: str) -> bool:
        if not self.token or not self.chat_id:
            log.warning("Telegram nao configurado (TELEGRAM_TOKEN/TELEGRAM_CHAT_ID). Aviso nao enviado.")
            return False

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": f"{assunto}\n{mensagem}" if assunto else mensagem,
            "parse_mode": "HTML",
        }
        try:
            r = requests.post(url, data=payload, timeout=10)
            if r.status_code == 200:
                return True
            log.error(f"Telegram envio falhou. Status: {r.status_code}, resp: {r.text}")
            return False
        except requests.RequestException as e:
            log.error(f"Erro ao chamar Telegram API: {e}")
            return False


class EmailNotificador:
    """Envia e-mail por SMTP com SSL."""

    def __init__(
        self,
        remetente: str | None,
        senha: str | None,
        destinatarios: list[str],
        copia: list[str] | None = None,
        host: str = "smtp.example.com",
        porta: int = 465,
    ):
        self.remetente = remetente
        self.senha = senha
        self.destinatarios = destinatarios
        self.copia = copia or []
        self.host = host
        self.porta = porta

    def enviar(self, assunto: str, mensagem: str) -> bool:
        if not self.remetente or not self.senha or not self.destinatarios:
            log.warning("E-mail nao configurado (EMAIL_REMETENTE/EMAIL_SENHA/EMAIL_DESTINATARIOS). Nao enviado.")
            return False

        msg = EmailMessage()
        msg["Subject"] = assunto
        msg["From"] = self.remetente
        msg["To"] = ", ".join(self.destinatarios)
        if self.copia:
            msg["Cc"] = ", ".join(self.copia)
        msg.set_content(mensagem)

        try:
            with smtplib.SMTP_SSL(self.host, self.porta) as smtp:
                smtp.login(self.remetente, self.senha)
                smtp.send_message(msg)
            return True
        except (smtplib.SMTPException, OSError) as erro:
            log.error(f"Erro ao enviar e-mail: {erro}")
            return False


class NotificadorConsole:
    """Guarda e mostra as mensagens no log, sem enviar nada (demo e testes)."""

    def __init__(self, canal: str):
        self.canal = canal
        self.enviadas: list[tuple[str, str]] = []

    def enviar(self, assunto: str, mensagem: str) -> bool:
        self.enviadas.append((assunto, mensagem))
        log.info(f"[{self.canal} simulado] {assunto}")
        return True
