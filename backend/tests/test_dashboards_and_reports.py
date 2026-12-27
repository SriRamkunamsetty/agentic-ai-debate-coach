"""Integration tests for Dashboards (all 4 roles) and Reports/Exports."""

from __future__ import annotations

import io
import os
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB = BACKEND_DIR / ".test_dashboards_reports.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["SECRET_KEY"] = "test-dashboards-reports-secret"
os.environ["UPLOAD_DIR"] = str(BACKEND_DIR / ".test_uploads")
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from database import SessionLocal, engine
import models
from routers.auth import hash_password
from main import app


class TestDashboardsAndReports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        def create_user(email: str, name: str, role: str) -> tuple[int, dict]:
            db = SessionLocal()
            try:
                user = models.User(
                    email=email,
                    hashed_password=hash_password("strong-pass-123"),
                    full_name=name,
                    role=role,
                )
                db.add(user)
                db.commit()
                db.refresh(user)
                uid = user.id
            finally:
                db.close()
            login = cls.client.post("/api/v1/auth/login", json={"email": email, "password": "strong-pass-123"})
            assert login.status_code == 200, login.text
            return uid, {"Authorization": f"Bearer {login.json()['access_token']}"}

        cls.learner_a_id, cls.learner_a_h = create_user("la@example.com", "Learner A", "Learner")
        cls.learner_b_id, cls.learner_b_h = create_user("lb@example.com", "Learner B", "Learner")
        cls.coach_id, cls.coach_h = create_user("coach@example.com", "Coach One", "Debate Coach")
        cls.educator_id, cls.educator_h = create_user("edu@example.com", "Educator One", "Educator")
        cls.admin_id, cls.admin_h = create_user("admin@example.com", "Admin One", "Administrator")

        # Assign ONLY Learner A to Coach One
        assign = cls.client.post("/api/v1/workflows/assignments", headers=cls.coach_h, json={"learner_id": cls.learner_a_id})
        assert assign.status_code == 200, assign.text

        # Create session + analysis + simulation turns + completion for Learner A
        s = cls.client.post(
            "/api/v1/sessions/create",
            headers=cls.learner_a_h,
            json={"title": "Policy Round", "topic": "Carbon pricing improves welfare"},
        )
        assert s.status_code == 200, s.text
        cls.session_a_id = s.json()["id"]

        cls.client.post(
            "/api/v1/argument-analysis/evaluate",
            headers=cls.learner_a_h,
            json={
                "session_id": cls.session_a_id,
                "speech_text": "Either we pass a carbon tax now or humanity is doomed. According to 2025 data, emissions fell 12%.",
            },
        )
        cls.client.post(
            "/api/v1/simulation/turn",
            headers=cls.learner_a_h,
            json={"session_id": cls.session_a_id, "user_argument": "Carbon pricing internalizes externalities effectively.", "opponent_persona": "The Academic"},
        )
        cls.client.post(f"/api/v1/sessions/{cls.session_a_id}/complete", headers=cls.learner_a_h)

    @classmethod
    def tearDownClass(cls):
        engine.dispose()
        if TEST_DB.exists():
            TEST_DB.unlink()

    def test_learner_dashboard_real_metrics_and_fallacy_fields(self):
        res = self.client.get(f"/api/v1/dashboards/learner/{self.learner_a_id}", headers=self.learner_a_h)
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertEqual(data["total_debates_completed"], 1)
        self.assertGreaterEqual(data["debates_this_week"], 1)
        self.assertIsNone(data["average_speech_pace_wpm"])
        self.assertEqual(data["most_frequent_fallacy"], "False Dilemma")
        self.assertGreaterEqual(data["most_frequent_fallacy_count"], 1)
        self.assertNotEqual(data["top_fallacy_avoided"], "False Dilemma")

    def test_coach_dashboard_respects_assignments(self):
        res = self.client.get(f"/api/v1/dashboards/coach/{self.coach_id}", headers=self.coach_h)
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertEqual(data["assignment_scope"], "assigned")
        assigned_ids = {item["user_id"] for item in data["assigned_learners"]}
        unassigned_ids = {item["user_id"] for item in data["unassigned_learners"]}
        self.assertIn(self.learner_a_id, assigned_ids)
        self.assertNotIn(self.learner_b_id, assigned_ids)
        self.assertIn(self.learner_b_id, unassigned_ids)
        self.assertEqual(data["assigned_students_count"], 1)
        self.assertEqual(data["pending_evaluations"], 1)

    def test_educator_dashboard_rankings_and_topics(self):
        res = self.client.get(f"/api/v1/dashboards/educator/{self.educator_id}", headers=self.educator_h)
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertEqual(data["total_enrolled_students"], 2)
        self.assertGreaterEqual(data["active_classes"], 1)
        self.assertGreaterEqual(len(data["student_rankings"]), 2)
        self.assertGreaterEqual(len(data["topic_breakdown"]), 1)

    def test_admin_dashboard_live_telemetry_and_agents(self):
        res = self.client.get("/api/v1/dashboards/admin", headers=self.admin_h)
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertGreaterEqual(data["active_ai_agents"], 7)
        self.assertIsNotNone(data["system_latency_ms"])
        self.assertIsNotNone(data["uptime_percentage"])
        self.assertGreaterEqual(data["total_requests"], 1)
        self.assertIn("Learner", data["role_distribution"])
        self.assertGreaterEqual(len(data["recent_audit_events"]), 1)

    def test_reports_summary_pdf_excel_and_async_fallback(self):
        summary = self.client.get(f"/api/v1/reports/export/summary/{self.session_a_id}", headers=self.learner_a_h)
        self.assertEqual(summary.status_code, 200, summary.text)
        self.assertIsNone(summary.json()["certificate_id"])

        pdf = self.client.get(f"/api/v1/reports/export/pdf/{self.session_a_id}", headers=self.learner_a_h)
        self.assertEqual(pdf.status_code, 200, pdf.text)
        self.assertTrue(pdf.content.startswith(b"%PDF"))

        excel = self.client.get(f"/api/v1/reports/export/excel/{self.session_a_id}", headers=self.learner_a_h)
        self.assertEqual(excel.status_code, 200, excel.text)
        try:
            from openpyxl import load_workbook

            wb = load_workbook(io.BytesIO(excel.content))
            self.assertIn("Argument Analyses", wb.sheetnames)
            self.assertIn("Simulation Turns", wb.sheetnames)
            self.assertIn("Coach Feedback", wb.sheetnames)
        except ImportError:
            pass

        queued = self.client.post(f"/api/v1/reports/export/pdf/{self.session_a_id}/async", headers=self.learner_a_h)
        self.assertEqual(queued.status_code, 200, queued.text)
        task_id = queued.json()["task_id"]
        status_res = self.client.get(f"/api/v1/reports/tasks/{task_id}", headers=self.learner_a_h)
        self.assertEqual(status_res.status_code, 200, status_res.text)
        if queued.json()["mode"] == "sync-fallback":
            dl = self.client.get(f"/api/v1/reports/tasks/{task_id}/download", headers=self.learner_a_h)
            self.assertEqual(dl.status_code, 200, dl.text)
            self.assertTrue(dl.content.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
