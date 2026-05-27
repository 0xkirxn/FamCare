from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import services, caregivers, slots, checkout

app = FastAPI(title="FamCare Booking API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(services.router)
app.include_router(caregivers.router)
app.include_router(slots.router)
app.include_router(checkout.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
