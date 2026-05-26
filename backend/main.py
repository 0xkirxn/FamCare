from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import services

app = FastAPI(title="FamCare Booking API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(services.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
