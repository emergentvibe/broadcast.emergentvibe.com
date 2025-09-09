from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import List

from ...core.database import get_db
from ...models.user import User
from ...models.track import Track
from ...core.auth import get_current_user


router = APIRouter()


class UserCreateRequest(BaseModel):
    username: str
    email: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    track_count: int = 0
    
    class Config:
        from_attributes = True


@router.post("/", response_model=UserResponse)
async def create_user(
    request: UserCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create or return the authenticated user. Ignores provided body if caller is authenticated."""
    # If user exists (due to auth), just return it
    user = current_user
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        track_count=0
    )


@router.get("/", response_model=List[UserResponse])
async def get_users(
    db: AsyncSession = Depends(get_db)
):
    """Get all users with their track counts"""
    
    stmt = select(User).order_by(User.created_at.desc())
    result = await db.execute(stmt)
    users = result.scalars().all()
    
    user_responses = []
    for user in users:
        # Count tracks for this user
        track_count_stmt = select(Track).where(Track.submitted_by == user.id)
        track_count_result = await db.execute(track_count_stmt)
        track_count = len(track_count_result.scalars().all())
        
        user_responses.append(UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            track_count=track_count
        ))
    
    return user_responses


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific user by ID"""
    
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Count tracks for this user
    track_count_stmt = select(Track).where(Track.submitted_by == user.id)
    track_count_result = await db.execute(track_count_stmt)
    track_count = len(track_count_result.scalars().all())
    
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        track_count=track_count
    )

