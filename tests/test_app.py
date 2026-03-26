import unittest
from unittest.mock import patch

from app import create_app


class AttendanceAppTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_health_without_database_url_reports_not_configured(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"status": "ok", "database": "not_configured"},
        )

    def test_feedback_rejects_invalid_rating(self):
        response = self.client.post(
            "/api/feedback",
            json={
                "userName": "Anirudh",
                "feedbackType": "Design",
                "rating": 7,
                "mood": "Happy",
                "recommend": "Yes",
                "message": "Nice app",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json()["error"], "Rating must be between 1 and 5."
        )

    def test_feedback_returns_database_error_when_save_fails(self):
        self.app.config["DATABASE_URL"] = "postgresql://example"

        with patch("app.psycopg") as fake_psycopg:
            fake_psycopg.connect.side_effect = RuntimeError("database offline")

            response = self.client.post(
                "/api/feedback",
                json={
                    "userName": "Anirudh",
                    "feedbackType": "Design",
                    "rating": 5,
                    "mood": "Happy",
                    "recommend": "Yes",
                    "message": "Nice app",
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("database offline", response.get_json()["error"])

    def test_health_reports_degraded_when_database_unavailable(self):
        self.app.config["DATABASE_URL"] = "postgresql://example"

        with patch("app.psycopg") as fake_psycopg:
            fake_psycopg.connect.side_effect = RuntimeError("database offline")

            response = self.client.get("/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["status"], "degraded")
        self.assertEqual(response.get_json()["database"], "unavailable")


if __name__ == "__main__":
    unittest.main()
