"""
middleware/security.py - Seguridad centralizada: headers, rate limiting, logging.
"""
import time
import traceback
import uuid
from collections import defaultdict
from typing import Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from config import settings
from database import RequestLog, SessionLocal

_request_counts: dict[str, list[float]] = defaultdict(list)
_login_counts: dict[str, list[float]] = defaultdict(list)


def _is_rate_limited(ip: str) -> bool:
    now = time.time()
    window = 60.0
    _request_counts[ip] = [t for t in _request_counts[ip] if now - t < window]
    if len(_request_counts[ip]) >= settings.RATE_LIMIT_PER_MINUTE:
        return True
    _request_counts[ip].append(now)
    return False


def _is_login_rate_limited(ip: str) -> bool:
    now = time.time()
    window = 60.0
    _login_counts[ip] = [t for t in _login_counts[ip] if now - t < window]
    if len(_login_counts[ip]) >= settings.LOGIN_RATE_LIMIT_PER_MINUTE:
        return True
    _login_counts[ip].append(now)
    return False


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Agrega headers de seguridad a todas las respuestas."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=()"
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'self'"
        if request.url.path.startswith("/auth"):
            response.headers["Cache-Control"] = "no-store"
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting por IP. Exento: /health, /docs, /openapi.json."""

    EXEMPT_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        forwarded_for = request.headers.get("x-forwarded-for", "")
        ip = forwarded_for.split(",")[0].strip() if forwarded_for else (request.client.host if request.client else "unknown")
        if request.url.path == "/auth/login" and _is_login_rate_limited(ip):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": f"Demasiados intentos de login. Limite: {settings.LOGIN_RATE_LIMIT_PER_MINUTE}/min"},
                headers={"Retry-After": "60"},
            )
        if _is_rate_limited(ip):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": f"Demasiadas peticiones. Limite: {settings.RATE_LIMIT_PER_MINUTE}/min"},
                headers={"Retry-After": "60"},
            )
        return await call_next(request)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log por peticion con request_id y persistencia en BD."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = uuid.uuid4().hex
        request.state.request_id = request_id
        start = time.perf_counter()
        response: Response | None = None
        error_text = None
        status_code = 500
        db = None
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception as exc:
            error_text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
            raise
        finally:
            duration = (time.perf_counter() - start) * 1000
            if response is not None:
                response.headers["X-Request-ID"] = request_id

            if request.url.path.startswith("/"):
                print(f"[HTTP] {request_id} {request.method} {request.url.path} -> {status_code} ({duration:.1f}ms)")

            try:
                db = SessionLocal()
                db.add(
                    RequestLog(
                        request_id=request_id,
                        metodo=request.method,
                        path=request.url.path,
                        status_code=status_code,
                        duracion_ms=duration,
                        ip=(
                            request.headers.get("x-forwarded-for", "").split(",")[0].strip()
                            if request.headers.get("x-forwarded-for", "")
                            else (request.client.host if request.client else None)
                        ),
                        user_agent=request.headers.get("user-agent"),
                        error=error_text,
                    )
                )
                db.commit()
            except Exception:
                pass
            finally:
                if db is not None:
                    try:
                        db.close()
                    except Exception:
                        pass
