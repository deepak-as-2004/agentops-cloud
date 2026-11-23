"""FastAPI dependencies for auth, tenant scoping, and DB sessions."""
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.auth_service import decode_token, get_user_by_id, get_membership
from app.models import User, Membership, OrgRole


async def get_current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    """Extract and validate the current user from Authorization header or JWT cookie."""
    token = None

    # Authorization header takes precedence (for API clients)
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[7:]
    else:
        # Fall back to httponly cookie (for browser sessions)
        token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user = await get_user_by_id(db, payload["sub"])
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    return user


async def get_org_membership(
    org_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Membership:
    """Validate that the current user is a member of the specified organization."""
    membership = await get_membership(db, current_user.id, org_id)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not a member of this organization",
        )
    return membership


def require_role(*roles: OrgRole):
    """Factory for a dependency that checks the user's org role."""
    async def check_role(membership: Membership = Depends(get_org_membership)) -> Membership:
        if membership.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {', '.join(r.value for r in roles)}",
            )
        return membership
    return check_role


# Common role checks
require_owner = require_role(OrgRole.OWNER)
require_admin = require_role(OrgRole.OWNER, OrgRole.ADMIN)
require_developer = require_role(OrgRole.OWNER, OrgRole.ADMIN, OrgRole.DEVELOPER)
require_viewer = require_role(OrgRole.OWNER, OrgRole.ADMIN, OrgRole.DEVELOPER, OrgRole.VIEWER)
