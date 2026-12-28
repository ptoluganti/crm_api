from fastapi import FastAPI
from app.routers.healthz import router as healthz_router

app = FastAPI(title="My FastAPI Application", 
              description="This is a sample FastAPI application", 
              version="1.0.1")

app.include_router(healthz_router)
