from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import initialize_database
from app.errors import register_exception_handlers
from app.request_context import RequestContextMiddleware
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

app.add_middleware(RequestContextMiddleware)
register_exception_handlers(app)

app.include_router(healthz_router)
app.include_router(books_router)
