from fastapi import APIRouter

router = APIRouter()


@router.get(
    "/",
    tags=["Healthz"],
    summary="Healthz route",
    description="Returns the health status of the application",
)
def healthz():
    return {"status": "ok"}
