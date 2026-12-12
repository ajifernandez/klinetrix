from fastapi import APIRouter

from app.features.api_registry import register_feature_routes

api_router = APIRouter()
register_feature_routes(api_router)
