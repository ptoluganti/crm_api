from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import initialize_database
from app.routers.books import router as books_router
from app.routers.healthz import router as healthz_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="My FastAPI Application", 
              description="This is a sample FastAPI application", 
              version="1.0.1",
              lifespan=lifespan)

app.include_router(healthz_router)
app.include_router(books_router)
