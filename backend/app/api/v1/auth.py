import secrets
from typing import Annotated
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.limits import limiter
from app.models.user import User
from app.schemas.auth import (
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter()
settings = get_settings()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(f"{settings.RATE_LIMIT_PER_MINUTE}/minute")
async def register(request: Request, data: UserRegister, db: Annotated[AsyncSession, Depends(get_db)]):
    try:
        user = await AuthService(db).register(data)
        return user
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/login", response_model=TokenResponse)
@limiter.limit(f"{settings.RATE_LIMIT_PER_MINUTE}/minute")
async def login(request: Request, data: UserLogin, db: Annotated[AsyncSession, Depends(get_db)]):
    try:
        return await AuthService(db).login(data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit(f"{settings.RATE_LIMIT_PER_MINUTE}/minute")
async def refresh_token(request: Request, data: RefreshTokenRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    try:
        return await AuthService(db).refresh(data.refresh_token)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: Annotated[User, Depends(get_current_user)]):
    return current_user


@router.get("/azure/login")
async def azure_login():
    if not settings.AZURE_AD_TENANT_ID or not settings.AZURE_AD_CLIENT_ID:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Azure AD not configured",
        )

    state = secrets.token_urlsafe(32)
    params = {
        "state": state,
        "client_id": settings.AZURE_AD_CLIENT_ID,
        "response_type": "code",
        "redirect_uri": settings.AZURE_AD_REDIRECT_URI,
        "scope": "openid profile email",
        "response_mode": "query",
    }
    url = f"https://login.microsoftonline.com/{settings.AZURE_AD_TENANT_ID}/oauth2/v2.0/authorize?{urlencode(params)}"
    response = RedirectResponse(url)
    response.set_cookie("azure_login_state", state, httponly=True, samesite="lax",
                        secure=settings.AZURE_AD_REDIRECT_URI.startswith("https://"), max_age=600,
                        path=f"{settings.API_V1_PREFIX}/auth/azure/callback")
    return response


@router.get("/azure/callback", response_model=TokenResponse)
async def azure_callback(
    request: Request,
    code: str = Query(...),
    state: str = Query(default=""),
    db: AsyncSession = Depends(get_db),
):
    if not settings.AZURE_AD_TENANT_ID:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Azure AD not configured")

    expected = request.cookies.get("azure_login_state")
    if not expected or not secrets.compare_digest(state.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Azure login state mismatch")

    token_url = f"https://login.microsoftonline.com/{settings.AZURE_AD_TENANT_ID}/oauth2/v2.0/token"
    async with httpx.AsyncClient() as client:
        token_resp = await client.post(token_url, data={
            "client_id": settings.AZURE_AD_CLIENT_ID,
            "client_secret": settings.AZURE_AD_CLIENT_SECRET,
            "code": code,
            "redirect_uri": settings.AZURE_AD_REDIRECT_URI,
            "grant_type": "authorization_code",
            "scope": "openid profile email",
        })
        if token_resp.status_code != 200:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Azure AD token exchange failed")

        tokens = token_resp.json()
        user_resp = await client.get(
            "https://graph.microsoft.com/v1.0/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        if user_resp.status_code != 200:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Failed to fetch user profile")

        profile = user_resp.json()

    user = await AuthService(db).get_or_create_azure_user(
        email=profile.get("mail") or profile.get("userPrincipalName"),
        full_name=profile.get("displayName", "Azure User"),
        azure_oid=profile["id"],
    )
    return AuthService(db)._create_tokens(user)
