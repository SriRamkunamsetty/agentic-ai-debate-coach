"""Firebase ID token verification helper.

Verifies Firebase Auth RS256 ID tokens cryptographically without requiring a
service account file when FIREBASE_PROJECT_ID is set:
  1. If `firebase_admin` is installed and initialized (or credentials are
     configured via FIREBASE_SERVICE_ACCOUNT_JSON / FIREBASE_SERVICE_ACCOUNT_PATH),
     uses `firebase_admin.auth.verify_id_token`.
  2. Otherwise, fetches Google's public SecureToken X.509 certificates, caches
     them per Cache-Control headers, and verifies the JWT signature, issuer,
     audience, and expiry using `python-jose`.

Tokens are NEVER accepted without cryptographic verification.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

from fastapi import HTTPException, status
from jose import JWTError, jwt

from config import settings

GOOGLE_CERTS_URL = "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"

_cert_lock = threading.Lock()
_cached_certs: Dict[str, str] = {}
_certs_expire_at: float = 0.0
_firebase_admin_app: Optional[Any] = None
_firebase_admin_init_attempted = False


def _try_get_firebase_admin_auth() -> Optional[Any]:
    """Initialize firebase_admin lazily if installed and credentials exist."""
    global _firebase_admin_app, _firebase_admin_init_attempted
    if _firebase_admin_app is not None:
        from firebase_admin import auth as fb_auth
        return fb_auth
    if _firebase_admin_init_attempted:
        return None
    _firebase_admin_init_attempted = True

    sa_json = getattr(settings, "FIREBASE_SERVICE_ACCOUNT_JSON", "") or ""
    sa_path = getattr(settings, "FIREBASE_SERVICE_ACCOUNT_PATH", "") or ""
    if not sa_json and not sa_path:
        return None

    try:
        import firebase_admin
        from firebase_admin import auth as fb_auth, credentials

        if firebase_admin._apps:
            _firebase_admin_app = firebase_admin.get_app()
            return fb_auth

        if sa_json:
            cred = credentials.Certificate(json.loads(sa_json))
        else:
            cred = credentials.Certificate(sa_path)

        options = {"projectId": settings.FIREBASE_PROJECT_ID} if settings.FIREBASE_PROJECT_ID else None
        _firebase_admin_app = firebase_admin.initialize_app(cred, options)
        return fb_auth
    except Exception:
        # Fall back to public X.509 cert verification if FIREBASE_PROJECT_ID is set.
        return None


def _get_google_public_certs(force_refresh: bool = False) -> Dict[str, str]:
    """Fetch and cache Google's Firebase SecureToken X.509 public certificates."""
    global _cached_certs, _certs_expire_at
    now = time.time()
    with _cert_lock:
        if not force_refresh and _cached_certs and now < _certs_expire_at:
            return _cached_certs

        try:
            req = urllib.request.Request(GOOGLE_CERTS_URL, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                certs = json.loads(resp.read().decode("utf-8"))
                cache_control = resp.headers.get("Cache-Control", "")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
            if _cached_certs:
                return _cached_certs
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to retrieve Firebase public signing certificates.",
            ) from exc

        max_age = 3600
        match = re.search(r"max-age=(\d+)", cache_control)
        if match:
            max_age = max(60, min(int(match.group(1)), 86400))

        _cached_certs = certs
        _certs_expire_at = now + max_age
        return _cached_certs


def _normalize_claims(claims: Dict[str, Any]) -> Dict[str, Any]:
    uid = claims.get("uid") or claims.get("user_id") or claims.get("sub")
    if not uid or not isinstance(uid, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase ID token is missing a valid user identifier.",
        )
    email = claims.get("email")
    if not email or not isinstance(email, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase account must include an email address.",
        )
    firebase_meta = claims.get("firebase") or {}
    provider = firebase_meta.get("sign_in_provider") if isinstance(firebase_meta, dict) else None
    return {
        "uid": uid,
        "email": email.strip().lower(),
        "email_verified": bool(claims.get("email_verified", False)),
        "name": (claims.get("name") or "").strip(),
        "picture": (claims.get("picture") or "").strip() or None,
        "sign_in_provider": provider or "firebase",
    }


def verify_firebase_id_token(id_token: str) -> Dict[str, Any]:
    """Verify a Firebase ID token and return normalized user claims."""
    if not id_token or len(id_token.strip()) < 20:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid Firebase ID token is required.",
        )
    token = id_token.strip()

    # Path 1: firebase-admin SDK when service account credentials are provided.
    fb_auth = _try_get_firebase_admin_auth()
    if fb_auth is not None:
        try:
            claims = fb_auth.verify_id_token(token, check_revoked=False)
            return _normalize_claims(claims)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Firebase ID token verification failed.",
            ) from exc

    # Path 2: RS256 verification via Google's SecureToken X.509 certificates.
    project_id = (getattr(settings, "FIREBASE_PROJECT_ID", "") or "").strip()
    if not project_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase authentication is not configured on the server. Set FIREBASE_PROJECT_ID in backend/.env.",
        )

    try:
        unverified_header = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed Firebase ID token header.",
        ) from exc

    kid = unverified_header.get("kid")
    alg = unverified_header.get("alg")
    if alg != "RS256" or not kid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unsupported Firebase ID token algorithm or missing key ID.",
        )

    certs = _get_google_public_certs()
    cert_pem = certs.get(kid)
    if not cert_pem:
        certs = _get_google_public_certs(force_refresh=True)
        cert_pem = certs.get(kid)
    if not cert_pem:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase signing key not recognized.",
        )

    expected_issuer = f"https://securetoken.google.com/{project_id}"
    try:
        claims = jwt.decode(
            token,
            cert_pem,
            algorithms=["RS256"],
            audience=project_id,
            issuer=expected_issuer,
            options={"verify_exp": True, "verify_iat": True, "verify_aud": True, "verify_iss": True},
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Firebase ID token.",
        ) from exc

    now = time.time()
    auth_time = claims.get("auth_time")
    if auth_time is not None and float(auth_time) > now + 300:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase ID token auth_time is in the future.",
        )

    return _normalize_claims(claims)
