"""Authentication service: JWT, password hashing, user management."""
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
import bcrypt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import User, Organization, Membership, OrgRole

settings = get_settings()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(user_id: str, expires_delta: timedelta | None = None) -> str:
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    return jwt.encode({"sub": user_id, "exp": expire, "type": "access"}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    return jwt.encode({"sub": user_id, "exp": expire, "type": "refresh"}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return None


def make_slug(name: str) -> str:
    import re
    slug = name.lower().strip()
    slug = re.sub(r'[^a-z0-9\s-]', '', slug)
    slug = re.sub(r'[\s]+', '-', slug)
    return re.sub(r'-+', '-', slug).strip('-')


async def register_user(db: AsyncSession, email: str, password: str, full_name: str) -> tuple[User, Organization, Membership]:
    existing = await db.execute(select(User).where(User.email == email.lower()))
    if existing.scalar_one_or_none():
        raise ValueError("Email already registered")

    user = User(email=email.lower().strip(), full_name=full_name.strip(), hashed_password=hash_password(password))
    db.add(user)
    await db.flush()

    base_slug = make_slug(full_name)
    slug = base_slug
    counter = 0
    while True:
        existing_org = await db.execute(select(Organization).where(Organization.slug == slug))
        if not existing_org.scalar_one_or_none():
            break
        counter += 1
        slug = f"{base_slug}-{counter}"

    org = Organization(name=f"{full_name}'s Workspace", slug=slug, description="Personal workspace")
    db.add(org)
    await db.flush()

    membership = Membership(user_id=user.id, org_id=org.id, role=OrgRole.OWNER)
    db.add(membership)
    await db.flush()
    return user, org, membership


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email.lower()))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.hashed_password):
        return None
    if not user.is_active:
        return None
    return user


async def get_user_by_id(db: AsyncSession, user_id: str) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_orgs(db: AsyncSession, user_id: str) -> list[dict]:
    result = await db.execute(
        select(Organization, Membership.role)
        .join(Membership, Membership.org_id == Organization.id)
        .where(Membership.user_id == user_id)
        .order_by(Organization.created_at)
    )
    return [{"id": org.id, "name": org.name, "slug": org.slug, "role": role.value if hasattr(role, 'value') else role} for org, role in result.all()]


async def get_membership(db: AsyncSession, user_id: str, org_id: str) -> Membership | None:
    result = await db.execute(select(Membership).where(Membership.user_id == user_id, Membership.org_id == org_id))
    return result.scalar_one_or_none()
