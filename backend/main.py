from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import services, caregivers, slots, checkout, bookings, websocket, auth, wallet
from middleware.rate_limit import RateLimitMiddleware

app = FastAPI(
    title="FamCare Booking API",
    description="Home healthcare multi-service booking engine with atomic checkout",
    version="1.0.0",
)

# Rate limiting (before other middleware)
app.add_middleware(RateLimitMiddleware)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# REST API routers
app.include_router(auth.router)
app.include_router(services.router)
app.include_router(caregivers.router)
app.include_router(slots.router)
app.include_router(checkout.router)
app.include_router(bookings.router)
app.include_router(wallet.router)

# WebSocket router
app.include_router(websocket.router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/")
async def root():
    return {
        "name": "FamCare Booking API",
        "version": "1.0.0",
        "docs": "/docs",
        "features": [
            "JWT Authentication (register/login)",
            "Atomic multi-slot checkout with SELECT FOR UPDATE",
            "Duration-aware conflict detection",
            "Idempotency keys (prevent double-booking)",
            "Booking history & cancellation with refund logic",
            "Rate limiting (10 checkouts/min, 30 queries/min)",
            "Audit logging",
            "Real-time slot updates via WebSocket",
            "Caregiver availability windows",
        ],
    }
