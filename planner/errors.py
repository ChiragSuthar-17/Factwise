class ApiError(Exception):
    """Base class for all expected (client-caused) failures."""
    status = 400
    code = "bad_request"


class ValidationError(ApiError):
    code = "validation_error"


class NotFoundError(ApiError):
    status = 404
    code = "not_found"


class ConflictError(ApiError):
    status = 409
    code = "conflict"
