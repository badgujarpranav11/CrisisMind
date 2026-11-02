"""Authentication router for responder and commander login."""

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from database import get_user_by_username
from security import (
    auth_rate_limiter,
    check_rate_limit,
    create_access_token,
    get_current_user_from_header,
    revoke_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=6, max_length=128)


@router.post("/login")
def login(
    credentials: LoginRequest,
    _rate_limit: None = Depends(check_rate_limit(auth_rate_limiter)),
):
    """Authenticate responder/commander and return a signed bearer access token."""
    username = credentials.username.strip().lower()
    user = get_user_by_username(username)

    if not user or not verify_password(credentials.password, user["password_hash"], user["salt"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token({
        "sub": user["username"],
        "role": user["role"],
        "full_name": user["full_name"],
    })

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "username": user["username"],
            "role": user["role"],
            "full_name": user["full_name"],
        },
    }


@router.get("/me")
def get_current_profile(current_user: dict = Depends(get_current_user_from_header)):
    """Return verified profile details for the currently authenticated session."""
    return {"user": current_user}


@router.post("/logout")
def logout(authorization: str | None = Header(default=None)):
    """Client logout confirmation endpoint that revokes active bearer token."""
    if authorization and authorization.startswith("Bearer "):
        revoke_token(authorization)
    return {"message": "Logged out successfully"}

