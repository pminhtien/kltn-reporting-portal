from fastapi import APIRouter, Response, status

from app.modules.health import service
from app.modules.health.schemas import LivenessResponse, ReadinessResponse

router = APIRouter(prefix="/api/v1/health", tags=["Health"])


@router.get("/live", response_model=LivenessResponse)
def liveness(response: Response) -> LivenessResponse:
    # Không gọi get_engine hoặc thực hiện bất kỳ truy vấn nào tại đây.
    response.headers["Cache-Control"] = "no-store"
    return LivenessResponse()


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse, "description": "Not ready"}},
)
def readiness(response: Response) -> ReadinessResponse:
    result = service.check_database()
    response.headers["Cache-Control"] = "no-store"
    if result.status != "ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
