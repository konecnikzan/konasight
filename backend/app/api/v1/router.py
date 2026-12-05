from fastapi import APIRouter

from app.api.v1 import (
    ai_tools,
    dashboard,
    discovery,
    health,
    integrations,
    invitations,
    me,
    members,
    organizations,
)

api_router = APIRouter(prefix="/api/v1")
for module in (
    health,
    me,
    organizations,
    members,
    invitations,
    ai_tools,
    dashboard,
    integrations,
    discovery,
):
    api_router.include_router(module.router)
