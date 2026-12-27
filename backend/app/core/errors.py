class AppError(Exception):
    """Erro esperado, convertido em resposta HTTP pelo handler em app.main."""

    status_code = 500
    code = "INTERNAL_ERROR"

    def __init__(self, message: str, **extra: object) -> None:
        super().__init__(message)
        self.message = message
        self.extra = extra


class UnsupportedFileError(AppError):
    status_code = 415
    code = "UNSUPPORTED_FILE"


class FileTooLargeError(AppError):
    status_code = 413
    code = "FILE_TOO_LARGE"


class UnreadableFileError(AppError):
    status_code = 422
    code = "UNREADABLE_FILE"


class VisionNotSupportedError(AppError):
    status_code = 422
    code = "VISION_NOT_SUPPORTED"


class DuplicateDocumentError(AppError):
    status_code = 409
    code = "DUPLICATE_DOCUMENT"


class DocumentNotFoundError(AppError):
    status_code = 404
    code = "DOCUMENT_NOT_FOUND"


class LLMUnavailableError(AppError):
    status_code = 503
    code = "LLM_UNAVAILABLE"


class LLMAuthError(AppError):
    status_code = 401
    code = "LLM_AUTH_ERROR"


class LLMRateLimitError(AppError):
    status_code = 429
    code = "LLM_RATE_LIMITED"


class InvalidLLMConfigError(AppError):
    status_code = 422
    code = "LLM_INVALID_CONFIG"


class LLMResponseError(AppError):
    status_code = 502
    code = "LLM_INVALID_RESPONSE"
