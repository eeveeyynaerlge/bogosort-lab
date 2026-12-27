import os
import threading
import time
import uuid
import random

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
allowed_origins = os.environ.get("FRONTEND_ORIGIN", "*")
CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

jobs = {}
jobs_lock = threading.Lock()
active_lock = threading.Lock()
active_job_id = None

MAX_ARRAY_LENGTH = 7
MAX_ATTEMPTS = 100_000
MAX_RUNTIME_SECONDS = 8


def database_connection():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured.")
    return psycopg.connect(database_url, row_factory=dict_row)


def is_sorted(items):
    return all(items[i] <= items[i + 1] for i in range(len(items) - 1))


def run_job(job_id, original, max_attempts):
    global active_job_id
    started = time.monotonic()
    current = original[:]
    attempts = 0
    status = "running"
    message = "Still shuffling. Bogosort makes no promises."

    try:
        while attempts < max_attempts and time.monotonic() - started < MAX_RUNTIME_SECONDS:
            with jobs_lock:
                if jobs.get(job_id, {}).get("stop_requested"):
                    status = "stopped"
                    message = "Stopped by user."
                    break
            random.shuffle(current)
            attempts += 1

            if attempts % 250 == 0 or is_sorted(current):
                with jobs_lock:
                    job = jobs.get(job_id)
                    if job:
                        job.update({
                            "attempts": attempts,
                            "current_array": current[:],
                            "elapsed_seconds": time.monotonic() - started,
                        })

            if is_sorted(current):
                status = "sorted"
                message = f"Sorted in {attempts:,} attempt(s). A triumph of probability!"
                break

        if status == "running":
            if attempts >= max_attempts:
                status = "limit_reached"
                message = f"Stopped at the attempt limit ({max_attempts:,})."
            else:
                status = "time_limit"
                message = f"Stopped after the {MAX_RUNTIME_SECONDS}-second safety limit."

    except Exception as exc:
        status = "error"
        message = f"Server error: {type(exc).__name__}"

    finally:
        with jobs_lock:
            if job_id in jobs:
                jobs[job_id].update({
                    "status": status,
                    "attempts": attempts,
                    "current_array": current[:],
                    "elapsed_seconds": time.monotonic() - started,
                    "message": message,
                })
        with active_lock:
            if active_job_id == job_id:
                active_job_id = None


@app.get("/")
def home():
    return jsonify({"service": "Bogosort Lab API", "status": "online"})


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/api/start")
def start():
    global active_job_id
    data = request.get_json(silent=True) or {}
    items = data.get("array")
    max_attempts = data.get("max_attempts", 10_000)

    if not isinstance(items, list) or not 2 <= len(items) <= MAX_ARRAY_LENGTH:
        return jsonify({"error": f"Array must contain 2–{MAX_ARRAY_LENGTH} items."}), 400
    if any(type(x) is not int for x in items) or len(set(items)) != len(items):
        return jsonify({"error": "Array items must be unique integers."}), 400
    if not isinstance(max_attempts, int) or not 1 <= max_attempts <= MAX_ATTEMPTS:
        return jsonify({"error": f"Attempt limit must be between 1 and {MAX_ATTEMPTS:,}."}), 400

    with active_lock:
        if active_job_id is not None:
            return jsonify({"error": "A sort is already running. Stop it or wait for it to finish."}), 409
        job_id = str(uuid.uuid4())
        active_job_id = job_id

    with jobs_lock:
        jobs[job_id] = {
            "status": "running",
            "attempts": 0,
            "current_array": items[:],
            "elapsed_seconds": 0.0,
            "message": "Job started.",
            "stop_requested": False,
        }

    thread = threading.Thread(target=run_job, args=(job_id, items[:], max_attempts), daemon=True)
    thread.start()
    return jsonify({"job_id": job_id}), 202


@app.get("/api/status/<job_id>")
def status(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            return jsonify({"error": "Job not found. It may have expired or the server restarted."}), 404
        return jsonify(job)


@app.post("/api/stop/<job_id>")
def stop(job_id):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            return jsonify({"error": "Job not found."}), 404
        job["stop_requested"] = True
    return jsonify({"message": "Stop requested."})


def contribution_score(items):
    ordered = sorted(items)
    correct = sum(1 for index, value in enumerate(items) if value == ordered[index])
    return correct, round(correct / len(items) * 100)


@app.get("/api/shared")
def get_shared():
    try:
        with database_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    best_array AS array,
                    best_percent AS percent,
                    jsonb_array_length(best_array) AS length,
                    attempts,
                    EXTRACT(EPOCH FROM updated_at)::double precision AS updated_at
                FROM contributions
                ORDER BY best_percent DESC, updated_at ASC
                """
            ).fetchall()
            count = conn.execute("SELECT COUNT(*) AS total FROM contributions").fetchone()["total"]

        entries = [
            {
                "array": row["array"],
                "correct_positions": round(float(row["percent"]) * row["length"] / 100),
                "length": row["length"],
                "percent": float(row["percent"]),
                "attempts": row["attempts"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]
        return jsonify({"list_length": count, "contributions": entries})
    except (psycopg.Error, RuntimeError):
        app.logger.exception("Could not read shared contributions")
        return jsonify({"error": "The shared contribution database is temporarily unavailable."}), 503


@app.post("/api/contribute")
def contribute():
    data = request.get_json(silent=True) or {}
    client_id = data.get("client_id")
    items = data.get("array")
    attempts = data.get("attempts", 0)

    if not isinstance(client_id, str) or not 8 <= len(client_id) <= 80:
        return jsonify({"error": "A valid anonymous device ID is required."}), 400
    if not isinstance(items, list) or not 2 <= len(items) <= MAX_ARRAY_LENGTH:
        return jsonify({"error": f"Array must contain 2–{MAX_ARRAY_LENGTH} items."}), 400
    if any(type(value) is not int for value in items) or len(set(items)) != len(items):
        return jsonify({"error": "Array items must be unique integers."}), 400
    if not isinstance(attempts, int) or not 0 <= attempts <= MAX_ATTEMPTS:
        return jsonify({"error": "Invalid attempt count."}), 400

    correct, percent = contribution_score(items)

    try:
        with database_connection() as conn:
            updated = conn.execute(
                """
                INSERT INTO contributions
                    (client_id, best_array, best_percent, attempts, updated_at)
                VALUES (%s, %s, %s, %s, NOW())
                ON CONFLICT (client_id) DO UPDATE SET
                    best_array = EXCLUDED.best_array,
                    best_percent = EXCLUDED.best_percent,
                    attempts = EXCLUDED.attempts,
                    updated_at = NOW()
                WHERE
                    EXCLUDED.best_percent > contributions.best_percent
                    OR (
                        EXCLUDED.best_percent = contributions.best_percent
                        AND EXCLUDED.attempts < contributions.attempts
                    )
                RETURNING best_percent
                """,
                (client_id, Jsonb(items), percent, attempts),
            ).fetchone()

            if updated is None:
                best = conn.execute(
                    "SELECT best_percent FROM contributions WHERE client_id = %s",
                    (client_id,),
                ).fetchone()
                best_percent = float(best["best_percent"])
                accepted = False
            else:
                best_percent = float(updated["best_percent"])
                accepted = True

            count = conn.execute("SELECT COUNT(*) AS total FROM contributions").fetchone()["total"]

        return jsonify({
            "accepted": accepted,
            "list_length": count,
            "your_best_percent": best_percent,
        })
    except (psycopg.Error, RuntimeError):
        app.logger.exception("Could not save shared contribution")
        return jsonify({"error": "The shared contribution database is temporarily unavailable."}), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
