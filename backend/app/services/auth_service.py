from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    session_claims,
    get_password_hash,
    verify_password,
)
from app.models.auth_session import AuthSession
from app.models.user import User, UserRole
from app.schemas.auth import TokenResponse, UserLogin, UserRegister


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def register(self, data: UserRegister) -> User:
        existing = await self.db.execute(select(User).where(User.email == data.email))
        if existing.scalar_one_or_none():
            raise ValueError("Email already registered")

        user = User(
            email=data.email,
            hashed_password=get_password_hash(data.password),
            full_name=data.full_name,
            role=UserRole.VIEWER,
        )
        self.db.add(user)
        await self.db.flush()
        return user

    async def login(self, data: UserLogin) -> TokenResponse:
        result = await self.db.execute(select(User).where(User.email == data.email))
        user = result.scalar_one_or_none()

        if not user or not user.hashed_password or not verify_password(data.password, user.hashed_password):
            raise ValueError("Invalid email or password")

        if not user.is_active:
            raise ValueError("Account is deactivated")

        return await self.start_session(user)

    async def refresh(self, refresh_token: str) -> TokenResponse | None:
        claims = session_claims(refresh_token, "refresh")
        if claims is None:
            return None
        user_id, session_id, refresh_id = claims
        session = await self.db.get(AuthSession, session_id, with_for_update=True)
        now = datetime.now(timezone.utc)
        if session is None or session.user_id != user_id or session.expires_at <= now:
            return None
        user = await self.db.get(User, user_id)
        if session.refresh_id != refresh_id or not user or not user.is_active:
            await self.db.delete(session)
            return None
        session.refresh_id = uuid4()
        return self._create_tokens(user, session)

    async def logout(self, refresh_token: str) -> None:
        claims = session_claims(refresh_token, "refresh")
        if claims is not None:
            user_id, session_id, _ = claims
            await self.db.execute(delete(AuthSession).where(
                AuthSession.id == session_id, AuthSession.user_id == user_id,
            ))

    async def get_or_create_azure_user(
        self, email: str, full_name: str, azure_oid: str
    ) -> User:
        result = await self.db.execute(select(User).where(User.azure_ad_oid == azure_oid))
        user = result.scalar_one_or_none()

        if user:
            if not user.is_active:
                raise ValueError("Account is deactivated")
            return user

        result = await self.db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if user:
            raise ValueError("This email already belongs to another sign-in method")

        user = User(
            email=email,
            full_name=full_name,
            azure_ad_oid=azure_oid,
            role=UserRole.VIEWER,
        )
        self.db.add(user)
        await self.db.flush()
        return user

    async def start_session(self, user: User) -> TokenResponse:
        now = datetime.now(timezone.utc)
        await self.db.execute(delete(AuthSession).where(
            AuthSession.user_id == user.id, AuthSession.expires_at <= now,
        ))
        session = AuthSession(id=uuid4(), user_id=user.id, refresh_id=uuid4(),
                              expires_at=now + timedelta(days=get_settings().REFRESH_TOKEN_EXPIRE_DAYS))
        self.db.add(session)
        await self.db.flush()
        return self._create_tokens(user, session)

    def _create_tokens(self, user: User, session: AuthSession) -> TokenResponse:
        token_data = {"sub": str(user.id), "role": user.role.value, "sid": str(session.id)}
        lifetime = min(timedelta(minutes=get_settings().ACCESS_TOKEN_EXPIRE_MINUTES),
                       session.expires_at - datetime.now(timezone.utc))
        return TokenResponse(
            access_token=create_access_token(token_data, lifetime),
            refresh_token=create_refresh_token({**token_data, "jti": str(session.refresh_id)}, session.expires_at),
        )
