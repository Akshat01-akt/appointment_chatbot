"""SQLAlchemy models. Import each model module here so Alembic sees it on Base.metadata."""

from app.models.booking import (
    Appointment,
    AppointmentReminder,
    AppointmentStatusHistory,
    Customer,
)
from app.models.conversation import Conversation, Message, ReceptionistConfig
from app.models.device_token import DeviceToken
from app.models.email_template import EmailTemplate, OrganizationEmailSettings
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.location import Location
from app.models.masters import Qualification, Specialty, SpecialtyStarterService
from app.models.notification import Notification
from app.models.organization import (
    DoctorGrant,
    Invitation,
    Membership,
    MembershipLocation,
    Organization,
    OrganizationMailSettings,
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
from app.models.voice import VoiceCall, VoiceLine

__all__ = [
    "DeviceToken",
    "VoiceCall",
    "VoiceLine",
    "EmailTemplate",
    "OrganizationEmailSettings",
    "Appointment",
    "AppointmentReminder",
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
    "Notification",
    "Organization",
    "OrganizationMailSettings",
    "PatientOtp",
    "PatientSession",
    "Qualification",
    "ReceptionistConfig",
    "Service",
    "Session",
    "Specialty",
    "SpecialtyStarterService",
    "Staff",
    "StaffAvailability",
    "StaffLocation",
    "StaffService",
    "User",
]
