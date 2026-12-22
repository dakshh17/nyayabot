from fastapi import APIRouter
from src.api.v1.endpoints import chat, health, lookup

api_router = APIRouter()

api_router.include_router(chat.router, tags=["chat"])
api_router.include_router(lookup.router, tags=["lookup"])
api_router.include_router(health.router, tags=["health"])
