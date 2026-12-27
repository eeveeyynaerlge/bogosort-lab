import os
import threading
import time
import uuid
import random
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
allowed_origins = os.environ.get("FRONTEND_ORIGIN", "*")
CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

jobs = {}
jobs_lock = threading.Lock()
active_lock = threading.Lock()
active_job_id = None

# One best contribution per browser/device. Shared across all visitors to this process.
shared_contributions = {}
shared_lock = threading.Lock()

MAX_ARRAY_LENGTH = 7
MAX_ATTEMPTS = 100_000
MAX_RUNTIME_SECONDS = 8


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

            # Publish progress in batches to keep lock contention low.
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
    # A stop request is recorded; the worker checks it between shuffle batches.
    # The event is attached to the job to avoid unsafe thread termination.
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
    with shared_lock:
        entries = sorted(
            shared_contributions.values(),
            key=lambda item: (-item["percent"], item["updated_at"]),
        )
        return jsonify({
            "list_length": len(entries),
            "contributions": entries,
        })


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
    now = time.time()

    with shared_lock:
        previous = shared_contributions.get(client_id)
        is_better = (
            previous is None
            or percent > previous["percent"]
            or (percent == previous["percent"] and attempts < previous["attempts"])
        )

        if is_better:
            shared_contributions[client_id] = {
                "array": items[:],
                "correct_positions": correct,
                "length": len(items),
                "percent": percent,
                "attempts": attempts,
                "updated_at": now,
            }
        elif previous is not None:
            previous["last_seen"] = now

        return jsonify({
            "accepted": is_better,
            "list_length": len(shared_contributions),
            "your_best_percent": shared_contributions[client_id]["percent"],
        })



if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)