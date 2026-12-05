from fastapi import APIRouter

from app.api.v1 import health, invitations, me, members, organizations

api_router = APIRouter(prefix="/api/v1")
for module in (health, me, organizations, members, invitations):
    api_router.include_router(module.router)
