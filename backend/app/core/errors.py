from fastapi import Request, status
from fastapi.responses import JSONResponse


class CareOpsError(Exception):
    """Base domain error mapped to consistent HTTP JSON responses."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    error_code: str = "careops_error"

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(CareOpsError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "not_found"


class ConflictError(CareOpsError):
    status_code = status.HTTP_409_CONFLICT
    error_code = "conflict"


class ValidationError(CareOpsError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    error_code = "validation_error"


class ForbiddenPolicyError(CareOpsError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "policy_forbidden"


class ExternalServiceUnavailableError(CareOpsError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "external_service_unavailable"


async def careops_error_handler(_request: Request, exc: CareOpsError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            }
        },
    )
