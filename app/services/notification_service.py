"""Notification Service Simulator.

Simulates sending notifications (email, SMS, etc.) as part of
workflow step execution.
"""

from typing import Any

from app.core.logging_config import get_logger

logger = get_logger("services.notification")


class NotificationService:
    """Simulates notification delivery."""

    def send(
        self,
        notification_type: str,
        recipient: str,
        subject: str,
        body: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Simulate sending a notification.

        Returns:
            Delivery result with status.
        """
        logger.info(
            "notification_sent",
            type=notification_type,
            recipient=recipient,
            subject=subject,
        )

        return {
            "status": "delivered",
            "type": notification_type,
            "recipient": recipient,
            "subject": subject,
            "message_id": f"msg-{id(self)}-{hash(subject) % 10000:04d}",
        }

    def notify_workflow_result(
        self,
        workflow_name: str,
        workflow_id: str,
        decision: str,
        recipient_name: str,
    ) -> dict[str, Any]:
        """Send a workflow decision notification."""
        subject = f"Workflow {workflow_name}: {decision.upper()}"
        body = (
            f"Dear {recipient_name},\n\n"
            f"Your {workflow_name.replace('_', ' ')} request (ID: {workflow_id}) "
            f"has been {decision}.\n\n"
            f"Please contact support if you have questions."
        )

        return self.send(
            notification_type="email",
            recipient=recipient_name,
            subject=subject,
            body=body,
            metadata={
                "workflow_id": workflow_id,
                "workflow_name": workflow_name,
                "decision": decision,
            },
        )


# Global singleton
notification_service = NotificationService()
