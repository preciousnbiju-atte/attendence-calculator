"""Flask app for calculating student attendance insights and projections."""

import math
import os
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request

try:
    import psycopg
except ImportError:  # pragma: no cover - exercised in environments without PostgreSQL extras
    psycopg = None


def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__, template_folder="template")
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    app.config["DATABASE_URL"] = os.environ.get("DATABASE_URL", "").strip()

    def get_static_version():
        """Return a cache-busting version based on local file timestamps."""
        static_dir = Path(app.root_path) / "static"
        latest_mtime = max(
            (path.stat().st_mtime for path in static_dir.glob("*") if path.is_file()),
            default=0,
        )
        return int(latest_mtime)

    def get_db_connection():
        """Open a PostgreSQL connection using DATABASE_URL."""
        database_url = app.config.get("DATABASE_URL", "").strip()
        if not database_url:
            raise RuntimeError("DATABASE_URL is not configured.")
        if psycopg is None:
            raise RuntimeError(
                "PostgreSQL support requires the 'psycopg[binary]' package."
            )
        return psycopg.connect(database_url)

    def init_feedback_table():
        """Create the feedback table when PostgreSQL is available."""
        with get_db_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS feedback_entries (
                        id SERIAL PRIMARY KEY,
                        user_name TEXT NOT NULL DEFAULT '',
                        feedback_type TEXT NOT NULL,
                        rating INTEGER NOT NULL,
                        mood TEXT NOT NULL,
                        recommend TEXT NOT NULL,
                        message TEXT NOT NULL DEFAULT '',
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
            connection.commit()

    def serialize_feedback_row(row: Any):
        """Convert a feedback row into JSON-friendly keys."""
        return {
            "id": row["id"],
            "userName": row["user_name"],
            "feedbackType": row["feedback_type"],
            "rating": row["rating"],
            "mood": row["mood"],
            "recommend": row["recommend"],
            "message": row["message"],
            "createdAt": row["created_at"].isoformat(),
        }


    def build_projection(
        total_classes, attended_classes, extra_total, extra_attended, label
    ):
        """Return a projected attendance percentage for a future scenario."""
        new_total = total_classes + extra_total
        new_attended = attended_classes + extra_attended
        projected_percentage = round((new_attended / new_total) * 100, 2)
        return {
            "label": label,
            "value": projected_percentage,
        }


    def classes_needed_for_target(total_classes, attended_classes, target_percentage):
        """Calculate how many continuous attended classes are needed to hit a target."""
        current_percentage = (attended_classes / total_classes) * 100
        if current_percentage >= target_percentage:
            return 0

        target_ratio = target_percentage / 100
        return math.ceil(
            ((target_ratio * total_classes) - attended_classes) / (1 - target_ratio)
        )


    def calculate_attendance(total_classes, attended_classes, target_percentage):
        """Build the complete attendance summary shown on the dashboard."""
        absent_classes = total_classes - attended_classes
        current_percentage = round((attended_classes / total_classes) * 100, 2)
        target_ratio = target_percentage / 100

        classes_needed = classes_needed_for_target(
            total_classes, attended_classes, target_percentage
        )

        max_missable = math.floor((attended_classes / target_ratio) - total_classes)
        max_missable = max(max_missable, 0)

        next_class_if_attend = round(
            ((attended_classes + 1) / (total_classes + 1)) * 100, 2
        )
        next_class_if_miss = round((attended_classes / (total_classes + 1)) * 100, 2)

        attendance_gap = round(target_percentage - current_percentage, 2)

        projections = [
            build_projection(
                total_classes,
                attended_classes,
                3,
                3,
                "Attend next 3 classes",
            ),
            build_projection(
                total_classes,
                attended_classes,
                5,
                5,
                "Attend next 5 classes",
            ),
            build_projection(
                total_classes,
                attended_classes,
                3,
                0,
                "Miss next 3 classes",
            ),
            build_projection(
                total_classes,
                attended_classes,
                5,
                0,
                "Miss next 5 classes",
            ),
        ]

        milestone_targets = []
        for milestone in (75, 80, 85, 90):
            milestone_targets.append(
                {
                    "target": milestone,
                    "classes_needed": classes_needed_for_target(
                        total_classes, attended_classes, milestone
                    ),
                }
            )

        if current_percentage >= target_percentage:
            summary = f"You are safely above your target of {target_percentage:.2f}%."
            action_text = (
                f"You can miss {max_missable} more classes before dropping below target."
            )
            status_note = "Your attendance is in the safe zone right now."
        else:
            summary = f"You are currently below your target of {target_percentage:.2f}%."
            action_text = f"Attend the next {classes_needed} classes in a row to recover."
            status_note = "You need a short attendance streak to get back on track."

        return {
            "current_percentage": current_percentage,
            "absent_classes": absent_classes,
            "classes_needed": classes_needed,
            "max_missable": max_missable,
            "is_safe": current_percentage >= target_percentage,
            "target_percentage": round(target_percentage, 2),
            "attendance_gap": attendance_gap,
            "next_class_if_attend": next_class_if_attend,
            "next_class_if_miss": next_class_if_miss,
            "projections": projections,
            "milestone_targets": milestone_targets,
            "summary": summary,
            "action_text": action_text,
            "status_note": status_note,
        }

    def parse_feedback_payload(payload):
        """Validate feedback data received from the browser."""
        if not isinstance(payload, dict):
            raise ValueError("Feedback payload must be a JSON object.")

        user_name = str(payload.get("userName", "")).strip()
        feedback_type = str(payload.get("feedbackType", "")).strip()
        mood = str(payload.get("mood", "")).strip()
        recommend = str(payload.get("recommend", "")).strip()
        message = str(payload.get("message", "")).strip()

        try:
            rating = int(payload.get("rating", 0))
        except (TypeError, ValueError) as exc:
            raise ValueError("Rating must be a whole number between 1 and 5.") from exc

        if feedback_type not in {"Design", "Features", "Speed", "Bug"}:
            raise ValueError("Feedback type is invalid.")
        if mood not in {"Excited", "Happy", "Neutral", "Needs Work"}:
            raise ValueError("Mood is invalid.")
        if recommend not in {"Yes", "Maybe", "No"}:
            raise ValueError("Recommendation is invalid.")
        if not 1 <= rating <= 5:
            raise ValueError("Rating must be between 1 and 5.")

        return {
            "user_name": user_name,
            "feedback_type": feedback_type,
            "rating": rating,
            "mood": mood,
            "recommend": recommend,
            "message": message,
        }

    @app.route("/", methods=["GET", "POST"])
    def index():
        """Render the calculator form and computed attendance results."""
        result = None
        error = None

        inputs = {
            "total_classes": "",
            "attended_classes": "",
            "target_percentage": "75",
        }

        if request.method == "POST":
            inputs["total_classes"] = request.form.get("total_classes", "").strip()
            inputs["attended_classes"] = request.form.get("attended_classes", "").strip()
            inputs["target_percentage"] = request.form.get(
                "target_percentage", "75"
            ).strip()

            try:
                total_classes = int(inputs["total_classes"])
                attended_classes = int(inputs["attended_classes"])
                target_percentage = float(inputs["target_percentage"])

                if total_classes <= 0:
                    raise ValueError("Total classes must be greater than 0.")
                if attended_classes < 0:
                    raise ValueError("Attended classes cannot be negative.")
                if attended_classes > total_classes:
                    raise ValueError(
                        "Attended classes cannot be more than total classes."
                    )
                if not 1 <= target_percentage < 100:
                    raise ValueError("Target percentage must be between 1 and 99.99.")

                result = calculate_attendance(
                    total_classes, attended_classes, target_percentage
                )
            except ValueError as exc:
                error = str(exc)

        return render_template(
            "index.html",
            result=result,
            error=error,
            inputs=inputs,
            static_version=get_static_version(),
        )

    @app.get("/health")
    def health_check():
        """Return application and database health information."""
        database_url = app.config.get("DATABASE_URL", "").strip()
        if not database_url:
            return jsonify({"status": "ok", "database": "not_configured"}), 200

        try:
            init_feedback_table()
        except Exception as exc:  # pragma: no cover - exact DB errors vary
            return (
                jsonify(
                    {
                        "status": "degraded",
                        "database": "unavailable",
                        "details": str(exc),
                    }
                ),
                503,
            )

        return jsonify({"status": "ok", "database": "connected"}), 200

    @app.post("/api/feedback")
    def create_feedback():
        """Persist feedback in PostgreSQL and return the saved record."""
        try:
            payload = parse_feedback_payload(request.get_json(silent=True))
            init_feedback_table()
            with get_db_connection() as connection:
                with connection.cursor(row_factory=psycopg.rows.dict_row) as cursor:
                    cursor.execute(
                        """
                        INSERT INTO feedback_entries (
                            user_name,
                            feedback_type,
                            rating,
                            mood,
                            recommend,
                            message
                        )
                        VALUES (%(user_name)s, %(feedback_type)s, %(rating)s, %(mood)s, %(recommend)s, %(message)s)
                        RETURNING id, user_name, feedback_type, rating, mood, recommend, message, created_at
                        """,
                        payload,
                    )
                    row = cursor.fetchone()
                connection.commit()
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:  # pragma: no cover - exact DB errors vary
            return jsonify({"error": f"Unable to save feedback: {exc}"}), 503

        return jsonify({"message": "Feedback saved.", "feedback": serialize_feedback_row(row)}), 201

    @app.get("/api/feedback/latest")
    def latest_feedback():
        """Fetch the latest saved feedback from PostgreSQL."""
        try:
            init_feedback_table()
            with get_db_connection() as connection:
                with connection.cursor(row_factory=psycopg.rows.dict_row) as cursor:
                    cursor.execute(
                        """
                        SELECT id, user_name, feedback_type, rating, mood, recommend, message, created_at
                        FROM feedback_entries
                        ORDER BY created_at DESC, id DESC
                        LIMIT 1
                        """
                    )
                    row = cursor.fetchone()
        except Exception as exc:  # pragma: no cover - exact DB errors vary
            return jsonify({"error": f"Unable to load feedback: {exc}"}), 503

        if row is None:
            return jsonify({"feedback": None}), 200

        return jsonify({"feedback": serialize_feedback_row(row)}), 200

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
