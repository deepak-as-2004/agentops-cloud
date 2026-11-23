"""Organization and membership API routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Organization, Membership, User, OrgRole, AuditLog
from app.schemas import (
    OrgCreateRequest, OrgResponse, MemberResponse,
    InviteMemberRequest, UpdateRoleRequest,
)
from app.dependencies import get_current_user, get_org_membership, require_admin, require_owner
from app.services.auth_service import make_slug

router = APIRouter(prefix="/api/orgs", tags=["Organizations"])


@router.post("", response_model=OrgResponse, status_code=status.HTTP_201_CREATED)
async def create_org(
    req: OrgCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new organization."""
    base_slug = make_slug(req.name)
    slug = base_slug
    counter = 0
    while True:
        existing = await db.execute(select(Organization).where(Organization.slug == slug))
        if not existing.scalar_one_or_none():
            break
        counter += 1
        slug = f"{base_slug}-{counter}"

    org = Organization(name=req.name, slug=slug, description=req.description)
    db.add(org)
    await db.flush()

    # Creator becomes owner
    membership = Membership(user_id=current_user.id, org_id=org.id, role=OrgRole.OWNER)
    db.add(membership)
    await db.commit()

    return OrgResponse.model_validate(org)


@router.get("", response_model=list[OrgResponse])
async def list_orgs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List organizations the current user belongs to."""
    result = await db.execute(
        select(Organization)
        .join(Membership, Membership.org_id == Organization.id)
        .where(Membership.user_id == current_user.id)
        .order_by(Organization.created_at)
    )
    return [OrgResponse.model_validate(o) for o in result.scalars().all()]


@router.get("/{org_id}", response_model=OrgResponse)
async def get_org(
    org_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """Get organization details."""
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return OrgResponse.model_validate(org)


@router.put("/{org_id}", response_model=OrgResponse)
async def update_org(
    org_id: str,
    req: OrgCreateRequest,
    membership: Membership = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Update organization (admin+ required)."""
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    org.name = req.name
    if req.description is not None:
        org.description = req.description
    await db.commit()
    return OrgResponse.model_validate(org)


# ── Members ──

@router.get("/{org_id}/members", response_model=list[MemberResponse])
async def list_members(
    org_id: str,
    membership: Membership = Depends(get_org_membership),
    db: AsyncSession = Depends(get_db),
):
    """List organization members."""
    result = await db.execute(
        select(Membership, User.email, User.full_name)
        .join(User, User.id == Membership.user_id)
        .where(Membership.org_id == org_id)
        .order_by(Membership.created_at)
    )
    rows = result.all()
    return [
        MemberResponse(
            id=m.id, user_id=m.user_id, org_id=m.org_id,
            role=m.role.value if hasattr(m.role, 'value') else m.role,
            email=email, full_name=full_name, created_at=m.created_at,
        )
        for m, email, full_name in rows
    ]


@router.post("/{org_id}/members", response_model=MemberResponse, status_code=status.HTTP_201_CREATED)
async def invite_member(
    org_id: str,
    req: InviteMemberRequest,
    membership: Membership = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Invite a user to the organization (admin+ required)."""
    # Find user by email
    result = await db.execute(select(User).where(User.email == req.email.lower()))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found. They must register first.")

    # Check if already a member
    existing = await db.execute(
        select(Membership).where(
            Membership.user_id == user.id,
            Membership.org_id == org_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="User is already a member")

    new_membership = Membership(
        user_id=user.id,
        org_id=org_id,
        role=OrgRole(req.role),
    )
    db.add(new_membership)
    await db.commit()

    return MemberResponse(
        id=new_membership.id, user_id=user.id, org_id=org_id,
        role=req.role, email=user.email, full_name=user.full_name,
        created_at=new_membership.created_at,
    )


@router.put("/{org_id}/members/{user_id}/role")
async def update_member_role(
    org_id: str,
    user_id: str,
    req: UpdateRoleRequest,
    membership: Membership = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    """Update a member's role (owner only)."""
    result = await db.execute(
        select(Membership).where(
            Membership.user_id == user_id,
            Membership.org_id == org_id,
        )
    )
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Member not found")

    target.role = OrgRole(req.role)
    await db.commit()
    return {"message": "Role updated"}


@router.delete("/{org_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    org_id: str,
    user_id: str,
    membership: Membership = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Remove a member from the organization."""
    result = await db.execute(
        select(Membership).where(
            Membership.user_id == user_id,
            Membership.org_id == org_id,
        )
    )
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Member not found")

    if target.role == OrgRole.OWNER:
        raise HTTPException(status_code=400, detail="Cannot remove the organization owner")

    await db.delete(target)
    await db.commit()
