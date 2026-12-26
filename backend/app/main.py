
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os

from app.routers.evaluation import router as evaluation_router
from app.routers.auth import router as auth_router
from app.routers.restaurants import router as restaurants_router
from app.routers.menus import router as menus_router
from app.routers.cart import router as cart_router
from app.routers.orders import router as orders_router
from app.routers.genie import router as genie_router

app = FastAPI(
    title="Twiggy Commerce API",
    description="Restaurant discovery, menus, carts and food ordering.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        os.getenv("FRONTEND_URL", ""),
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(evaluation_router)
app.include_router(auth_router)
app.include_router(restaurants_router)
app.include_router(menus_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(genie_router)


@app.get("/")
def root():
    return {
        "message": "Twiggy Commerce API is running",
        "status": "healthy",
    }


@app.get("/health")
def health():
    return {"status": "ok"}
