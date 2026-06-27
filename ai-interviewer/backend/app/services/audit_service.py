import logging
from typing import Optional
from uuid import UUID

# We will configure this logger in app/core/logging.py
logger = logging.getLogger(__name__)

class AuditService:
    def log_event(
        self,
        event_type: str,
        user_id: Optional[UUID] = None,
        target_id: Optional[UUID] = None,
        details: Optional[dict] = None,
        status: str = "SUCCESS"
    ):
        """
        Logs an audit event.
        :param event_type: Type of event (e.g., "USER_LOGIN", "INTERVIEW_CREATED", "CANDIDATE_UPDATED")
        :param user_id: ID of the user who initiated the event
        :param target_id: ID of the resource affected by the event
        :param details: Additional details about the event
        :param status: Status of the event (e.g., "SUCCESS", "FAILURE")
        """
        log_data = {
            "event_type": event_type,
            "user_id": str(user_id) if user_id else None,
            "target_id": str(target_id) if target_id else None,
            "status": status,
            "details": details if details is not None else {}
        }
        logger.info("AUDIT_EVENT", extra={"audit": log_data})

audit_service = AuditService()
