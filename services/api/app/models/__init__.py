"""SQLAlchemy models. Import each model module here so Alembic sees it on Base.metadata."""

from app.models.booking import Appointment, AppointmentStatusHistory, Customer
from app.models.conversation import Conversation, Message, ReceptionistConfig
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.location import Location
from app.models.organization import (
    DoctorGrant,
    Invitation,
    Membership,
    MembershipLocation,
    Organization,
)
from app.models.patient import PatientOtp, PatientSession
from app.models.scheduling import (
    AvailabilityException,
    Service,
    Staff,
    StaffAvailability,
    StaffLocation,
    StaffService,
)
from app.models.user import EmailToken, Session, User

__all__ = [
    "Appointment",
    "AppointmentStatusHistory",
    "AvailabilityException",
    "Conversation",
    "Customer",
    "EmailToken",
    "Invitation",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "Location",
    "Membership",
    "DoctorGrant",
    "MembershipLocation",
    "Message",
    "Organization",
    "PatientOtp",
    "PatientSession",
    "ReceptionistConfig",
    "Service",
    "Session",
    "Staff",
    "StaffAvailability",
    "StaffLocation",
    "StaffService",
    "User",
]
