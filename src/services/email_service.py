"""Gmail SMTP email delivery service with STARTTLS (587), SSL (465) fallback, and keyring/.env auth."""

from __future__ import annotations

import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from src.config import AppConfig
from src.utils.security import get_gmail_password, redact_secrets
from src.utils.validators import validate_email


def _format_smtp_error(exc: Exception, password: str, stage: str) -> str:
    """Categorize SMTP/network/SSL errors without exposing credentials."""
    safe_msg = redact_secrets(str(exc), [password])
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return f"SMTP authentication failed ({stage}): {safe_msg}"
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return f"SMTP recipients refused ({stage}): {safe_msg}"
    if isinstance(exc, smtplib.SMTPServerDisconnected):
        return f"SMTP server disconnected ({stage}): {safe_msg}"
    if isinstance(exc, ssl.SSLError):
        return f"SSL/TLS error ({stage}): {safe_msg}"
    if isinstance(exc, ConnectionRefusedError):
        return f"Connection refused ({stage}): {safe_msg}"
    if isinstance(exc, TimeoutError):
        return f"Connection timed out ({stage}): {safe_msg}"
    if isinstance(exc, smtplib.SMTPException):
        return f"SMTP error ({stage}): {safe_msg}"
    return f"Network/OS error ({stage}): {safe_msg}"


class EmailService:
    """Sends multipart HTML + plain-text emails via Gmail SMTP (587 STARTTLS / 465 SSL)."""

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or AppConfig()

    def _send_via_port(
        self,
        port: int,
        sender_email: str,
        receivers: list[str],
        msg_str: str,
        password: str,
    ) -> None:
        """Connect, authenticate, and submit one email on the given port."""
        ctx = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(
                self.config.smtp_host,
                port,
                timeout=self.config.smtp_timeout,
                context=ctx,
            ) as server:
                server.login(sender_email, password)
                server.sendmail(sender_email, receivers, msg_str)
        else:
            with smtplib.SMTP(
                self.config.smtp_host,
                port,
                timeout=self.config.smtp_timeout,
            ) as server:
                server.ehlo()
                server.starttls(context=ctx)
                server.ehlo()
                server.login(sender_email, password)
                server.sendmail(sender_email, receivers, msg_str)

    def send_email(
        self,
        sender_email: str,
        receiver_email: str | list[str],
        subject: str,
        html_body: str,
        text_body: str,
        app_password: Optional[str] = None,
        max_retries: int = 0,
    ) -> tuple[bool, str]:
        """Send exactly one email via primary port (587) with optional fallback to 465."""
        if not validate_email(sender_email):
            return False, "Invalid sender email address."
        receivers = (
            [receiver_email]
            if isinstance(receiver_email, str)
            else [str(r).strip() for r in receiver_email if str(r).strip()]
        )
        if not receivers or not all(validate_email(r) for r in receivers):
            return False, "Invalid receiver email address."

        password = (
            app_password
            or self.config.gmail_app_password
            or get_gmail_password(sender_email)
        )
        if not password:
            return False, "Gmail App Password not found in .env or keyring."
        password = password.replace(" ", "")
        if len(password) != 16:
            return False, "Invalid Gmail App Password format: expected 16 characters."

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = sender_email
        msg["To"] = ", ".join(receivers)
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))
        msg_str = msg.as_string()

        ports = [self.config.smtp_port]
        if (
            self.config.smtp_fallback_enabled
            and self.config.smtp_fallback_port not in ports
        ):
            ports.append(self.config.smtp_fallback_port)

        errors: list[str] = []
        for port in ports:
            try:
                self._send_via_port(port, sender_email, receivers, msg_str, password)
                return True, f"Email accepted by Gmail SMTP on port {port}."
            except (
                smtplib.SMTPException,
                ssl.SSLError,
                ConnectionRefusedError,
                TimeoutError,
                OSError,
            ) as exc:
                errors.append(_format_smtp_error(exc, password, f"port {port}"))

        return False, " | ".join(errors)

    def test_connection(
        self, sender_email: str, app_password: Optional[str] = None
    ) -> tuple[bool, str]:
        """Test Gmail SMTP authentication without sending an email."""
        if not validate_email(sender_email):
            return False, "Invalid sender email address."
        password = (
            app_password
            or self.config.gmail_app_password
            or get_gmail_password(sender_email)
        )
        if not password:
            return False, "Gmail App Password not found in .env or keyring."
        password = password.replace(" ", "")
        if len(password) != 16:
            return False, "Invalid Gmail App Password format: expected 16 characters."

        ctx = ssl.create_default_context()
        try:
            with smtplib.SMTP(
                self.config.smtp_host,
                self.config.smtp_port,
                timeout=self.config.smtp_timeout,
            ) as server:
                server.ehlo()
                server.starttls(context=ctx)
                server.ehlo()
                server.login(sender_email, password)
            return True, f"Gmail SMTP authentication succeeded on port {self.config.smtp_port}."
        except Exception as exc:
            return False, _format_smtp_error(exc, password, f"port {self.config.smtp_port}")
