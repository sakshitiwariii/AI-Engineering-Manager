from rest_framework.exceptions import (
    AuthenticationFailed,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler


class AppError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, 401)


class AuthorizationError(AppError):
    def __init__(self, message: str = "Not authorized"):
        super().__init__(message, 403)


class NotFoundError(AppError):
    def __init__(self, resource: str, identifier=None):
        msg = f"{resource} not found"
        if identifier:
            msg += f": {identifier}"
        super().__init__(msg, 404)


class AppValidationError(AppError):
    def __init__(self, message: str):
        super().__init__(message, 422)


class AnalysisError(AppError):
    def __init__(self, message: str):
        super().__init__(message, 500)


class ExternalServiceError(AppError):
    def __init__(self, service: str, message: str):
        super().__init__(f"{service} error: {message}", 502)


def custom_exception_handler(exc, context):
    if isinstance(exc, AppError):
        return Response({"error": exc.message}, status=exc.status_code)

    response = exception_handler(exc, context)
    if response is not None:
        error_data = response.data
        if isinstance(error_data, dict):
            if "detail" in error_data:
                response.data = {"error": str(error_data["detail"])}
            else:
                messages = []
                for field, errs in error_data.items():
                    if isinstance(errs, list):
                        msg = " ".join(str(e) for e in errs)
                    else:
                        msg = str(errs)
                    if field in ("non_field_errors", "detail"):
                        messages.append(msg)
                    else:
                        messages.append(f"{field}: {msg}")
                response.data = {"error": " | ".join(messages) if messages else "Validation failed"}
        elif isinstance(error_data, list):
            response.data = {"error": " ".join(str(e) for e in error_data)}
        return response

    return Response({"error": str(exc)}, status=500)
