import smtplib
import ssl
import time
from email.message import EmailMessage

RETRIES = 3
BASE_BACKOFF = 5.0


def send_email(secrets: dict, subject: str, html: str) -> int:
    smtp = secrets["smtp"]
    mail_from = secrets.get("mail_from") or smtp["user"]
    mail_to = secrets["mail_to"]
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = mail_from
    message["To"] = mail_to
    message.set_content("本报为 HTML 格式，请使用支持 HTML 的邮件客户端查看。")
    message.add_alternative(html, subtype="html")

    last_error: Exception | None = None
    for attempt in range(1, RETRIES + 1):
        try:
            context = ssl.create_default_context()
            if smtp.get("use_ssl", True):
                with smtplib.SMTP_SSL(smtp["host"], smtp["port"], context=context, timeout=30) as server:
                    server.login(smtp["user"], smtp["auth_code"])
                    server.send_message(message)
            else:
                with smtplib.SMTP(smtp["host"], smtp["port"], timeout=30) as server:
                    server.starttls(context=context)
                    server.login(smtp["user"], smtp["auth_code"])
                    server.send_message(message)
            return attempt
        except (smtplib.SMTPException, OSError) as error:
            last_error = error
            if attempt < RETRIES:
                time.sleep(BASE_BACKOFF * attempt)
    raise RuntimeError(f"邮件发送失败: {last_error}")
