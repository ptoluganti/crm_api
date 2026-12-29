from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.auth import authenticate
from app.database import initialize_database
from app.errors import register_exception_handlers
from app.middleware import add_request_ids
from app.routers.books import router as books_router
from app.routers.healthz import router as healthz_router
from app.version import VERSION


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="My FastAPI Application",
              description="This is a sample FastAPI application",
              version=VERSION,
              lifespan=lifespan)

# The last middleware added runs first, so request IDs exist before authentication.
app.middleware("http")(authenticate)
app.middleware("http")(add_request_ids)
register_exception_handlers(app)

app.include_router(healthz_router)
app.include_router(books_router)
