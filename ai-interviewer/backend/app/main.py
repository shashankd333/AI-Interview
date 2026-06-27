import logging
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import os
import uuid # Import uuid for generating request IDs
import time # Import time for measuring request duration

from app.core.config import settings
from app.core.exceptions import APIException, NotFoundException, UnauthorizedException, ForbiddenException, ConflictException, ValidationException, ServiceUnavailableException
from app.api.v1.routers import api_router
from app.core.logging import setup_logging # Ensure logging is set up early
from app.db.session import create_db_and_tables # New import

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

# --- FastAPI Application Lifecycle Events ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup events
    logger.info("Application startup initiated.")
    
    # --- Development-only: Create database tables ---
    # In a production environment, you would use Alembic migrations.
    # This is for convenience during local development/testing.
    logger.info("Attempting to create database tables (development mode)...")
    try:
        await create_db_and_tables()
        logger.info("Database tables created/verified.")
    except Exception as e:
        logger.error(f"Failed to create database tables on startup: {e}", exc_info=True)
        # Depending on severity, you might want to exit here or just log.
        # For now, we'll allow the app to start but log the error.

    # Here you can add code that runs before the application starts serving requests,
    # e.g., connect to Redis, initialize LLM clients, etc.
    # For now, we'll just log.
    logger.info("Application startup completed.")
    yield
    # Shutdown events
    logger.info("Application shutdown initiated.")
    # Here you can add code that runs when the application is shutting down,
    # e.g., close database connections, flush logs, etc.
    logger.info("Application shutdown completed.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# --- Request Logging Middleware ---
@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = str(uuid.uuid4())
    start_time = time.time()
    logger.info(f"Request {request_id}: Incoming {request.method} {request.url.path}")

    response = await call_next(request)

    process_time = time.time() - start_time
    logger.info(f"Request {request_id}: Finished {request.method} {request.url.path} in {process_time:.4f}s with status {response.status_code}")
    return response

# --- CORS Middleware ---
if settings.BACKEND_CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# --- Static Files for TTS Audio ---
# Ensure the static directory exists
STATIC_DIR = "static" # Relative to the backend directory
AUDIO_DIR = os.path.join(STATIC_DIR, "audio")

# Create directories if they don't exist
os.makedirs(AUDIO_DIR, exist_ok=True)

app.mount(f"/{STATIC_DIR}", StaticFiles(directory=STATIC_DIR), name=STATIC_DIR)
logger.info(f"Static files mounted at /{STATIC_DIR} from directory {STATIC_DIR}")


# --- API Routers ---
app.include_router(api_router, prefix=settings.API_V1_STR)

# --- Global Exception Handlers ---
@app.exception_handler(APIException)
async def api_exception_handler(request: Request, exc: APIException):
    logger.error(f"API Exception caught: {exc.detail}", exc_info=True, extra={"request_id": request.headers.get("X-Request-ID")})
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=exc.headers
    )

@app.exception_handler(NotFoundException)
async def not_found_exception_handler(request: Request, exc: NotFoundException):
    logger.warning(f"NotFoundException: {exc.detail}", extra={"request_id": request.headers.get("X-Request-ID")})
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": exc.detail},
    )

@app.exception_handler(UnauthorizedException)
async def unauthorized_exception_handler(request: Request, exc: UnauthorizedException):
    logger.warning(f"UnauthorizedException: {exc.detail}", extra={"request_id": request.headers.get("X-Request-ID")})
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": exc.detail},
        headers={"WWW-Authenticate": "Bearer"},
    )

@app.exception_handler(ForbiddenException)
async def forbidden_exception_handler(request: Request, exc: ForbiddenException):
    logger.warning(f"ForbiddenException: {exc.detail}", extra={"request_id": request.headers.get("X-Request-ID")})
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"detail": exc.detail},
    )

@app.exception_handler(ConflictException)
async def conflict_exception_handler(request: Request, exc: ConflictException):
    logger.warning(f"ConflictException: {exc.detail}", extra={"request_id": request.headers.get("X-Request-ID")})
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": exc.detail},
    )

@app.exception_handler(ValidationException)
async def validation_exception_handler(request: Request, exc: ValidationException):
    logger.warning(f"ValidationException: {exc.detail}", extra={"request_id": request.headers.get("X-Request-ID")})
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.detail},
    )

@app.exception_handler(ServiceUnavailableException)
async def service_unavailable_exception_handler(request: Request, exc: ServiceUnavailableException):
    logger.error(f"ServiceUnavailableException: {exc.detail}", exc_info=True, extra={"request_id": request.headers.get("X-Request-ID")})
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": exc.detail},
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled exception: {exc}", extra={"request_id": request.headers.get("X-Request-ID")})
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected error occurred."},
    )