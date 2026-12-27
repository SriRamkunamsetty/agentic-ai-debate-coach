from datetime import datetime, timedelta, timezone
import secrets
from typing import List, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from config import IS_VERCEL, settings
from database import get_db
from services.firebase_auth import verify_firebase_id_token
from services.security import new_refresh_token, record_audit, token_hash, utc_now_naive
import models
import schemas

router = APIRouter(prefix="/api/v1/auth", tags=["User Authentication & Role-Based Access"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
VALID_ROLES = ["Learner", "Debate Coach", "Educator", "Administrator"]


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def _legacy_sha256(password: str) -> str:
    import hashlib
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(password: str, stored_hash: str) -> bool:
    if len(stored_hash) == 64 and all(char in "0123456789abcdef" for char in stored_hash.lower()):
        import hmac
        return hmac.compare_digest(_legacy_sha256(password), stored_hash.lower())
    return pwd_context.verify(password, stored_hash)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    return jwt.encode({**data, "exp": expire, "iat": now, "type": "access"}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate JWT token.") from exc
    if payload.get("type", "access") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token type.")
    return payload


def _rehydrate_ephemeral_user(payload: dict, db: Session) -> Optional[models.User]:
    """Re-create a verified JWT's user row on ephemeral Vercel SQLite cold starts.

    On Vercel serverless without a shared PostgreSQL DATABASE_URL, each function
    instance has its own /tmp/logos_ai.db. Parallel dashboard requests can land on
    a fresh instance where the signed-in user row does not yet exist, causing 401
    bounces back to /login. This helper ONLY runs on Vercel SQLite fallback mode
    and ONLY after decode_access_token() has cryptographically verified SECRET_KEY.
    """
    email = (payload.get("sub") or "").strip().lower()
    user_id = payload.get("user_id")
    if not email or not isinstance(user_id, int):
        return None

    existing_by_email = db.query(models.User).filter(models.User.email == email).first()
    if existing_by_email is not None:
        return existing_by_email if existing_by_email.is_active else None

    role = payload.get("role")
    if role not in VALID_ROLES:
        role = "Learner"

    display_name = (payload.get("full_name") or email.split("@")[0] or "Debater").strip()[:120]
    firebase_uid = (payload.get("firebase_uid") or "").strip() or None
    auth_provider = (payload.get("auth_provider") or "firebase").strip()
    photo_url = (payload.get("photo_url") or "").strip() or None

    # Reserve the original user_id when free so /dashboards/learner/{id} matches.
    id_taken = db.query(models.User.id).filter(models.User.id == user_id).first() is not None
    kwargs = dict(
        email=email,
        hashed_password=hash_password(secrets.token_urlsafe(32)),
        full_name=display_name,
        role=role,
        experience_level="Intermediate",
        preferred_topics="Technology, Ethics, Policy",
        presentation_domains="Public Speaking, Keynotes, Parliamentary",
        learning_goals="Reduce filler words, Master cross-examination counterarguments",
        coaching_preferences="Real-time alerts, Post-session logic audits",
        firebase_uid=firebase_uid,
        auth_provider=auth_provider,
        photo_url=photo_url,
        last_login_at=utc_now_naive(),
    )
    if not id_taken:
        kwargs["id"] = user_id

    user = models.User(**kwargs)
    try:
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError:
        db.rollback()
        return (
            db.query(models.User)
            .filter((models.User.id == user_id) | (models.User.email == email))
            .first()
        )


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.User:
    payload = decode_access_token(token)
    user_id = payload.get("user_id")
    if not isinstance(user_id, int):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token claims.")
    ephemeral_sqlite = IS_VERCEL and settings.DATABASE_URL.startswith("sqlite")
    token_email = (payload.get("sub") or "").strip().lower()
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user and ephemeral_sqlite and token_email and user.email != token_email:
        # On ephemeral Vercel SQLite, separate cold containers can independently assign id=1.
        user = db.query(models.User).filter(models.User.email == token_email).first()
    if not user and ephemeral_sqlite:
        user = _rehydrate_ephemeral_user(payload, db)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authenticated user is inactive or missing.")
    return user


def require_role(allowed_roles: List[str]):
    def role_checker(current_user: models.User = Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Access denied for role '{current_user.role}'.")
        return current_user
    return role_checker


def _issue_refresh_token(user: models.User, db: Session) -> str:
    raw = new_refresh_token()
    db.add(models.RefreshToken(user_id=user.id, token_hash=token_hash(raw), expires_at=utc_now_naive() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)))
    return raw


def _token_for_user(user: models.User, db: Session, *, is_new_user: Optional[bool] = None) -> dict:
    claims = {
        "sub": user.email,
        "user_id": user.id,
        "role": user.role,
        "full_name": user.full_name,
        "firebase_uid": user.firebase_uid,
        "auth_provider": user.auth_provider or "local",
        "photo_url": user.photo_url,
    }
    payload = {
        "access_token": create_access_token(claims),
        "token_type": "bearer",
        "user_id": user.id,
        "role": user.role,
        "full_name": user.full_name,
        "refresh_token": _issue_refresh_token(user, db),
        "email": user.email,
        "photo_url": user.photo_url,
        "auth_provider": user.auth_provider or "local",
    }
    if is_new_user is not None:
        payload["is_new_user"] = is_new_user
    return payload


@router.get("/admin/users", response_model=List[schemas.AdminUserSummary])
def list_users(limit: int = Query(default=100, ge=1, le=500), offset: int = Query(default=0, ge=0), current_user: models.User = Depends(require_role(["Administrator"])), db: Session = Depends(get_db)):
    return db.query(models.User).order_by(models.User.created_at.desc(), models.User.id.desc()).offset(offset).limit(limit).all()


@router.patch("/admin/users/{user_id}/role", response_model=schemas.AdminUserSummary)
def update_user_role(user_id: int, payload: schemas.AdminRoleUpdate, current_user: models.User = Depends(require_role(["Administrator"])), db: Session = Depends(get_db)):
    target = db.query(models.User).filter(models.User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User was not found.")
    if target.id == current_user.id and payload.role != "Administrator":
        raise HTTPException(status_code=400, detail="An administrator cannot demote their own account.")
    if target.role == "Administrator" and payload.role != "Administrator" and db.query(models.User).filter(models.User.role == "Administrator", models.User.is_active.is_(True)).count() <= 1:
        raise HTTPException(status_code=400, detail="The final administrator cannot be demoted.")
    target.role = payload.role
    record_audit(db, "user.role_changed", user_id=current_user.id, resource_type="user", resource_id=target.id, detail=payload.role)
    db.commit()
    db.refresh(target)
    return target


@router.post("/register", response_model=schemas.Token)
def register_user(user_data: schemas.UserRegister, db: Session = Depends(get_db)):
    email = user_data.email.strip().lower()
    if db.query(models.User).filter(models.User.email == email).first():
        raise HTTPException(status_code=400, detail="Account with this email already exists.")
    requested_role = user_data.role if user_data.role in VALID_ROLES else "Learner"
    role = requested_role if settings.ALLOW_SELF_ASSIGN_ROLES and not settings.is_production else "Learner"
    new_user = models.User(email=email, hashed_password=hash_password(user_data.password), full_name=user_data.full_name.strip(), role=role, experience_level=user_data.experience_level or "Intermediate", preferred_topics=user_data.preferred_topics or "Technology, Ethics, Policy", presentation_domains="Public Speaking, Keynotes, Parliamentary", learning_goals="Reduce filler words, Master cross-examination counterarguments", coaching_preferences="Real-time alerts, Post-session logic audits")
    db.add(new_user)
    db.flush()
    record_audit(db, "user.registered", user_id=new_user.id, resource_type="user", resource_id=new_user.id)
    response = _token_for_user(new_user, db)
    db.commit()
    return response


@router.post("/login", response_model=schemas.Token)
def login_user(credentials: schemas.UserLogin, db: Session = Depends(get_db)):
    email = credentials.email.strip().lower()
    user = db.query(models.User).filter(models.User.email == email).first()
    now = utc_now_naive()
    if user and user.locked_until and user.locked_until > now:
        raise HTTPException(status_code=423, detail="Account temporarily locked after repeated failures.")
    if not user or not verify_password(credentials.password, user.hashed_password):
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= settings.MAX_FAILED_LOGINS:
                user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
                user.failed_login_attempts = 0
            record_audit(db, "auth.login_failed", user_id=user.id, resource_type="user", resource_id=user.id)
            db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password credentials.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is inactive.")
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    if len(user.hashed_password) == 64 and all(char in "0123456789abcdef" for char in user.hashed_password.lower()):
        user.hashed_password = hash_password(credentials.password)
    response = _token_for_user(user, db)
    record_audit(db, "auth.login_succeeded", user_id=user.id, resource_type="user", resource_id=user.id)
    db.commit()
    return response


@router.post("/token", response_model=schemas.Token)
def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return login_user(schemas.UserLogin(email=form_data.username, password=form_data.password), db)


@router.post("/firebase", response_model=schemas.Token)
def firebase_sign_in(payload: schemas.FirebaseAuthRequest, db: Session = Depends(get_db)):
    """Exchange a verified Firebase ID token (Google Sign-In or Email/Password) for a backend session."""
    claims = verify_firebase_id_token(payload.id_token)
    uid = claims["uid"]
    email = claims["email"]
    email_verified = claims["email_verified"]
    provider = claims["sign_in_provider"]
    photo_url = claims["picture"]
    now = utc_now_naive()

    user = db.query(models.User).filter(models.User.firebase_uid == uid).first()
    is_new_user = False

    if user is None:
        existing_by_email = db.query(models.User).filter(models.User.email == email).first()
        if existing_by_email is not None:
            if not email_verified:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists. Verify your email or sign in with Google/password first.",
                )
            user = existing_by_email
            if user.firebase_uid and user.firebase_uid != uid:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This email is already linked to another Firebase identity.",
                )
            user.firebase_uid = uid
            if not user.auth_provider or user.auth_provider == "local":
                user.auth_provider = provider
            if photo_url and not user.photo_url:
                user.photo_url = photo_url
        else:
            is_new_user = True
            display_name = (payload.full_name or claims["name"] or email.split("@")[0]).strip()
            if len(display_name) < 2:
                display_name = "Debater"
            requested_role = payload.role if payload.role in VALID_ROLES else "Learner"
            role = requested_role if settings.ALLOW_SELF_ASSIGN_ROLES and not settings.is_production else "Learner"
            user = models.User(
                email=email,
                hashed_password=hash_password(secrets.token_urlsafe(32)),
                full_name=display_name[:120],
                role=role,
                experience_level=(payload.experience_level or "Intermediate").strip() or "Intermediate",
                preferred_topics=(payload.preferred_topics or "Technology, Ethics, Policy").strip() or "Technology, Ethics, Policy",
                presentation_domains="Public Speaking, Keynotes, Parliamentary",
                learning_goals=(payload.learning_goals or "Reduce filler words, Master cross-examination counterarguments").strip()
                or "Reduce filler words, Master cross-examination counterarguments",
                coaching_preferences="Real-time alerts, Post-session logic audits",
                firebase_uid=uid,
                auth_provider=provider,
                photo_url=photo_url,
                last_login_at=now,
            )
            db.add(user)
            db.flush()
            record_audit(
                db,
                "user.registered_firebase",
                user_id=user.id,
                resource_type="user",
                resource_id=user.id,
                detail=provider,
            )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive.")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    if photo_url:
        user.photo_url = photo_url
    if provider and not is_new_user and (not user.auth_provider or user.auth_provider == "local"):
        user.auth_provider = provider

    response = _token_for_user(user, db, is_new_user=is_new_user)
    if not is_new_user:
        record_audit(
            db,
            "auth.firebase_login",
            user_id=user.id,
            resource_type="user",
            resource_id=user.id,
            detail=provider,
        )
    db.commit()
    return response


@router.post("/refresh", response_model=schemas.Token)
def refresh_access_token(payload: schemas.RefreshTokenRequest, db: Session = Depends(get_db)):
    stored = db.query(models.RefreshToken).filter(models.RefreshToken.token_hash == token_hash(payload.refresh_token)).first()
    now = utc_now_naive()
    if not stored or stored.revoked_at or stored.expires_at <= now or not stored.user or not stored.user.is_active:
        raise HTTPException(status_code=401, detail="Refresh token is invalid or expired.")
    stored.revoked_at = now
    user = stored.user
    response = _token_for_user(user, db)
    replacement = db.query(models.RefreshToken).filter(models.RefreshToken.token_hash == token_hash(response["refresh_token"])).first()
    if replacement:
        stored.replaced_by_id = replacement.id
    record_audit(db, "auth.token_refreshed", user_id=user.id, resource_type="user", resource_id=user.id)
    db.commit()
    return response


@router.post("/logout", response_model=schemas.MessageResponse)
def logout(payload: schemas.RefreshTokenRequest, db: Session = Depends(get_db)):
    stored = db.query(models.RefreshToken).filter(models.RefreshToken.token_hash == token_hash(payload.refresh_token)).first()
    if stored and not stored.revoked_at:
        stored.revoked_at = utc_now_naive()
        record_audit(db, "auth.logout", user_id=stored.user_id, resource_type="user", resource_id=stored.user_id)
        db.commit()
    return {"message": "Logged out."}


@router.get("/profile/me", response_model=schemas.UserProfileResponse)
def get_my_profile(current_user: models.User = Depends(get_current_user)):
    return current_user


@router.put("/profile/me", response_model=schemas.UserProfileResponse)
def update_my_profile(payload: Optional[schemas.UserProfileUpdate] = Body(default=None), full_name: Optional[str] = None, experience_level: Optional[str] = None, preferred_topics: Optional[str] = None, presentation_domains: Optional[str] = None, learning_goals: Optional[str] = None, coaching_preferences: Optional[str] = None, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    updates = payload.model_dump(exclude_none=True) if payload else {"full_name": full_name, "experience_level": experience_level, "preferred_topics": preferred_topics, "presentation_domains": presentation_domains, "learning_goals": learning_goals, "coaching_preferences": coaching_preferences}
    for field, value in updates.items():
        if value is not None and str(value).strip():
            setattr(current_user, field, str(value).strip())
    record_audit(db, "user.profile_updated", user_id=current_user.id, resource_type="user", resource_id=current_user.id)
    db.commit()
    db.refresh(current_user)
    return current_user
