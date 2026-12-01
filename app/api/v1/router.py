from fastapi import APIRouter

from app.api.v1.endpoints import health, patients

api_router = APIRouter()
api_router.include_router(health.router, prefix="/health", tags=["health"])
api_router.include_router(patients.router, prefix="/patients", tags=["patients"])
