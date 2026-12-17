from fastapi import APIRouter

from app.api.routes import budget, chat, faq, health, poi, translate, trips, users, weather
from app.api.routes import map as map_routes

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(chat.router)
api_router.include_router(trips.router)
api_router.include_router(poi.router)
api_router.include_router(weather.router)
api_router.include_router(budget.router)
api_router.include_router(translate.router)
api_router.include_router(faq.router)
api_router.include_router(map_routes.router)
api_router.include_router(users.router)