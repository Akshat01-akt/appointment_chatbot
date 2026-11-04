from fastapi import APIRouter

from app.api.v1.endpoints import (
    appointments,
    auth,
    conversations,
    email_templates,
    health,
    knowledge,
    locations,
    mail_settings,
    masters,
    notifications,
    organizations,
    patient,
    portal,
    public,
    receptionist,
    services,
    staff,
    voice,
)

# Ops endpoints live at the root for orchestrators; business APIs live under /api/v1.
api_router = APIRouter()
api_router.include_router(health.router)

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(auth.router)
v1_router.include_router(organizations.router)
v1_router.include_router(mail_settings.router)
v1_router.include_router(email_templates.router)
v1_router.include_router(locations.router)
v1_router.include_router(masters.router)
v1_router.include_router(services.router)
v1_router.include_router(staff.router)
v1_router.include_router(appointments.router)
v1_router.include_router(knowledge.router)
v1_router.include_router(receptionist.router)
v1_router.include_router(conversations.router)
v1_router.include_router(public.router)
v1_router.include_router(patient.router)
v1_router.include_router(portal.router)
v1_router.include_router(notifications.router)
v1_router.include_router(voice.router)
