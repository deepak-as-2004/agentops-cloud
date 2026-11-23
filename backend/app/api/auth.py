"""Authentication API routes."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.schemas import RegisterRequest, LoginRequest, UserResponse, AuthResponse
from app.services.auth_service import (
    register_user, authenticate_user, create_access_token,
    create_refresh_token, get_user_orgs,
)
from app.dependencies import get_current_user
from app.models import User
from app.services.rate_limiter import rate_limit

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
settings = get_settings()


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    req: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _limiter: None = Depends(rate_limit(max_requests=15, window_seconds=60, scope="ip")),
):
    """Register a new user and create their personal workspace."""
    try:
        user, org, membership = await register_user(db, req.email, req.password, req.full_name)
        await db.commit()
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)

    # Set secure httponly cookies
    is_secure = settings.ENVIRONMENT == "production" or request.url.scheme == "https"
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/auth",
    )

    return AuthResponse(
        user=UserResponse.model_validate(user),
        access_token=access_token,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    req: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _limiter: None = Depends(rate_limit(max_requests=20, window_seconds=60, scope="ip")),
):
    """Authenticate user and issue tokens."""
    user = await authenticate_user(db, req.email, req.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)

    is_secure = settings.ENVIRONMENT == "production" or request.url.scheme == "https"
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/auth",
    )

    return AuthResponse(
        user=UserResponse.model_validate(user),
        access_token=access_token,
    )


@router.post("/logout")
async def logout(request: Request, response: Response):
    """Clear authentication cookies."""
    is_secure = settings.ENVIRONMENT == "production" or request.url.scheme == "https"
    response.delete_cookie("access_token", path="/", secure=is_secure, httponly=True, samesite="lax")
    response.delete_cookie("refresh_token", path="/api/auth", secure=is_secure, httponly=True, samesite="lax")
    return {"message": "Logged out"}


@router.get("/me")
async def me(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Get current user profile and organizations."""
    orgs = await get_user_orgs(db, current_user.id)
    return {
        "user": UserResponse.model_validate(current_user),
        "organizations": orgs,
    }
