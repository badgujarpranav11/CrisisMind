"""Authentication router for responder and commander login."""

from fastapi import Request, Response, APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from database import get_user_by_username
from security import (
    DEFAULT_TOKEN_EXPIRATION_SECONDS,
    is_cookie_secure,
    validate_csrf_for_request,
    generate_csrf_token,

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
    response: Response = None,
    _rate_limit: None = Depends(check_rate_limit(auth_rate_limiter)),
):
    """Authenticate responder/commander, issue secure HttpOnly cookies, and return profile."""
    if response is None:
        response = Response()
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

    # Generate HMAC-signed CSRF token for hardened double-submit cookie protection
    csrf_token = generate_csrf_token()
    secure_flag = is_cookie_secure()

    # Issue HttpOnly authentication cookie
    response.set_cookie(
        key="crisismind_auth_token",
        value=token,
        max_age=DEFAULT_TOKEN_EXPIRATION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=secure_flag,
        path="/",
    )

    # Issue CSRF cookie (readable by JS to include in X-CSRF-Token header)
    response.set_cookie(
        key="crisismind_csrf_token",
        value=csrf_token,
        max_age=DEFAULT_TOKEN_EXPIRATION_SECONDS,
        httponly=False,
        samesite="lax",
        secure=secure_flag,
        path="/",
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "csrf_token": csrf_token,
        "user": {
            "username": user["username"],
            "role": user["role"],
            "full_name": user["full_name"],
        },
    }


@router.get("/me")
def get_current_profile(current_user: dict = Depends(get_current_user_from_header)):
    """Return verified profile details for the currently authenticated session."""
    user_data = dict(current_user)
    if "username" not in user_data and "sub" in user_data:
        user_data["username"] = user_data["sub"]
    return {"user": user_data}


@router.post("/logout")
def logout(
    request: Request = None,
    response: Response = None,
    authorization: str | None = Header(default=None),
):
    """Client logout confirmation endpoint that revokes active token and clears cookies."""
    token_to_revoke = None

    # 1. Check HttpOnly cookie
    if request and hasattr(request, "cookies"):
        cookie_tok = request.cookies.get("crisismind_auth_token")
        if cookie_tok and cookie_tok.strip():
            token_to_revoke = cookie_tok.strip()
            # If cookie authentication was used, validate CSRF token on logout
            validate_csrf_for_request(request)

    # 2. Check Authorization header
    if not token_to_revoke and authorization:
        clean = authorization.strip()
        if clean.lower().startswith("bearer "):
            token = clean[7:].strip()
            if token:
                token_to_revoke = token
        elif clean:
            token_to_revoke = clean

    if token_to_revoke:
        revoke_token(token_to_revoke)

    # Clear cookies on response if response object is available
    if response:
        secure_flag = is_cookie_secure()
        response.delete_cookie(
            key="crisismind_auth_token",
            path="/",
            httponly=True,
            samesite="lax",
            secure=secure_flag,
        )
        response.delete_cookie(
            key="crisismind_csrf_token",
            path="/",
            httponly=False,
            samesite="lax",
            secure=secure_flag,
        )

    return {"message": "Logged out successfully"}

