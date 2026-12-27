"""Tests for Firebase ID token exchange endpoint and schema migration v4."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB = BACKEND_DIR / ".test_firebase_auth.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["SECRET_KEY"] = "test-firebase-secret-key"
os.environ["FIREBASE_PROJECT_ID"] = "logos-test-project"
sys.path.insert(0, str(BACKEND_DIR))

from fastapi import HTTPException
from fastapi.testclient import TestClient

from main import app
from migrations import CURRENT_SCHEMA_VERSION, run_migrations
from database import engine


class TestFirebaseAuthEndpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        engine.dispose()
        if TEST_DB.exists():
            TEST_DB.unlink()

    def test_migration_reaches_version_4(self):
        self.assertEqual(CURRENT_SCHEMA_VERSION, 4)
        self.assertEqual(run_migrations(engine), 4)

    def test_google_signin_creates_account_and_logs_in(self):
        mock_claims = {
            "uid": "google-uid-12345",
            "email": "google.user@example.com",
            "email_verified": True,
            "name": "Google Debater",
            "picture": "https://example.com/avatar.png",
            "sign_in_provider": "google.com",
        }
        with patch("routers.auth.verify_firebase_id_token", return_value=mock_claims):
            first = self.client.post(
                "/api/v1/auth/firebase",
                json={"id_token": "x" * 40, "role": "Administrator"},
            )
            self.assertEqual(first.status_code, 200, first.text)
            data = first.json()
            self.assertTrue(data["is_new_user"])
            self.assertEqual(data["role"], "Learner")
            self.assertEqual(data["email"], "google.user@example.com")
            self.assertEqual(data["photo_url"], "https://example.com/avatar.png")
            self.assertEqual(data["auth_provider"], "google.com")
            self.assertTrue(data["access_token"])
            self.assertTrue(data["refresh_token"])

            # Second login reuses the same account.
            second = self.client.post("/api/v1/auth/firebase", json={"id_token": "x" * 40})
            self.assertEqual(second.status_code, 200, second.text)
            self.assertFalse(second.json()["is_new_user"])
            self.assertEqual(second.json()["user_id"], data["user_id"])

            # Returned JWT works against protected /profile/me endpoint.
            profile = self.client.get(
                "/api/v1/auth/profile/me",
                headers={"Authorization": f"Bearer {data['access_token']}"},
            )
            self.assertEqual(profile.status_code, 200, profile.text)
            self.assertEqual(profile.json()["photo_url"], "https://example.com/avatar.png")

    def test_unverified_firebase_email_cannot_hijack_existing_local_account(self):
        reg = self.client.post(
            "/api/v1/auth/register",
            json={"email": "local.owner@example.com", "password": "strong-password-123", "full_name": "Local Owner"},
        )
        self.assertEqual(reg.status_code, 200, reg.text)

        unverified_claims = {
            "uid": "attacker-uid-999",
            "email": "local.owner@example.com",
            "email_verified": False,
            "name": "Unverified",
            "picture": None,
            "sign_in_provider": "password",
        }
        with patch("routers.auth.verify_firebase_id_token", return_value=unverified_claims):
            res = self.client.post("/api/v1/auth/firebase", json={"id_token": "y" * 40})
            self.assertEqual(res.status_code, 409, res.text)

        verified_claims = {**unverified_claims, "email_verified": True}
        with patch("routers.auth.verify_firebase_id_token", return_value=verified_claims):
            res = self.client.post("/api/v1/auth/firebase", json={"id_token": "y" * 40})
            self.assertEqual(res.status_code, 200, res.text)
            self.assertFalse(res.json()["is_new_user"])
            self.assertEqual(res.json()["user_id"], reg.json()["user_id"])

    def test_missing_or_invalid_token_rejected(self):
        with patch(
            "routers.auth.verify_firebase_id_token",
            side_effect=HTTPException(status_code=401, detail="Invalid or expired Firebase ID token."),
        ):
            res = self.client.post("/api/v1/auth/firebase", json={"id_token": "z" * 40})
            self.assertEqual(res.status_code, 401)


if __name__ == "__main__":
    unittest.main()
