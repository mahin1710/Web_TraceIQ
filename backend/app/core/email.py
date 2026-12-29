import logging
from dataclasses import dataclass

logger = logging.getLogger("traceiq.email")


@dataclass
class OutboxMessage:
    to_email: str
    subject: str
    body: str
    token: str | None = None


class EmailService:
    """Email delivery abstraction. Captures messages in outbox for dev/test verification."""

    def __init__(self) -> None:
        self.outbox: list[OutboxMessage] = []

    def send_verification_email(self, to_email: str, token: str) -> None:
        subject = "Verify your TraceIQ email address"
        body = f"Use this verification token to verify your account: {token}"
        self.outbox.append(OutboxMessage(to_email=to_email, subject=subject, body=body, token=token))
        logger.info("Verification email queued for %s", to_email)

    def send_password_reset_email(self, to_email: str, token: str) -> None:
        subject = "Reset your TraceIQ password"
        body = f"Use this reset token to reset your password: {token}"
        self.outbox.append(OutboxMessage(to_email=to_email, subject=subject, body=body, token=token))
        logger.info("Password reset email queued for %s", to_email)

    def send_organization_invitation_email(
        self, to_email: str, org_name: str, role: str, token: str
    ) -> None:
        subject = f"You're invited to join {org_name} on TraceIQ"
        body = f"Accept your {role} invitation to {org_name} using token: {token}"
        self.outbox.append(OutboxMessage(to_email=to_email, subject=subject, body=body, token=token))
        logger.info("Organization invitation email queued for %s (%s)", to_email, org_name)


email_service = EmailService()
