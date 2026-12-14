from typing import Any


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        field_errors: dict[str, str] | None = None,
        extra: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.field_errors = field_errors
        self.extra = extra


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Phiên đăng nhập không hợp lệ hoặc đã hết hạn."):
        super().__init__(code="UNAUTHORIZED", message=message, status_code=401)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Bạn không có quyền thực hiện thao tác này."):
        super().__init__(code="FORBIDDEN", message=message, status_code=403)


class NotFoundError(AppError):
    def __init__(self, message: str = "Không tìm thấy dữ liệu yêu cầu."):
        super().__init__(code="NOT_FOUND", message=message, status_code=404)


class ConflictError(AppError):
    def __init__(
        self,
        message: str,
        code: str = "CONFLICT",
        extra: dict[str, Any] | None = None,
    ):
        super().__init__(code=code, message=message, status_code=409, extra=extra)


class ValidationAppError(AppError):
    def __init__(
        self,
        message: str = "Dữ liệu không hợp lệ.",
        field_errors: dict[str, str] | None = None,
        code: str = "VALIDATION_ERROR",
    ):
        super().__init__(
            code=code,
            message=message,
            status_code=422,
            field_errors=field_errors,
        )
