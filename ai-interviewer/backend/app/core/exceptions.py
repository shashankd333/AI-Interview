from fastapi import HTTPException, status

class APIException(HTTPException):
    """Base class for custom API exceptions."""
    def __init__(self, status_code: int, detail: str, headers: dict = None):
        super().__init__(status_code=status_code, detail=detail, headers=headers)

class NotFoundException(APIException):
    """Raised when a requested resource is not found."""
    def __init__(self, detail: str = "Resource not found"):
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail=detail)

class ConflictException(APIException):
    """Raised when there is a conflict with the current state of the resource."""
    def __init__(self, detail: str = "Conflict"):
        super().__init__(status_code=status.HTTP_409_CONFLICT, detail=detail)

class ForbiddenException(APIException):
    """Raised when the user does not have permission to access the resource."""
    def __init__(self, detail: str = "Forbidden"):
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

class UnauthorizedException(APIException):
    """Raised when authentication is required and has failed or has not been provided."""
    def __init__(self, detail: str = "Not authenticated", headers: dict = None):
        if headers is None:
            headers = {"WWW-Authenticate": "Bearer"}
        super().__init__(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers=headers)

# Specific Authentication Exceptions
class CredentialsException(UnauthorizedException):
    """Raised when credentials could not be validated."""
    def __init__(self, detail: str = "Could not validate credentials"):
        super().__init__(detail=detail)

class InactiveUserException(ForbiddenException):
    """Raised when an authenticated user is inactive."""
    def __init__(self, detail: str = "Inactive user"):
        super().__init__(detail=detail)

class InvalidTokenException(UnauthorizedException):
    """Raised when a JWT token is invalid or expired."""
    def __init__(self, detail: str = "Invalid token"):
        super().__init__(detail=detail)

class AuthError(ForbiddenException):
    """Generic authentication/authorization error."""
    def __init__(self, detail: str = "Not authorized"):
        super().__init__(detail=detail)

class ValidationException(APIException):
    """Raised when input validation fails."""
    def __init__(self, detail: str = "Validation error"):
        super().__init__(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)

class ServiceUnavailableException(APIException):
    """Raised when an external service is unavailable."""
    def __init__(self, detail: str = "Service unavailable"):
        super().__init__(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=detail)
