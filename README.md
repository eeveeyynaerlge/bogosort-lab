# Bogosort Lab

A deliberately inefficient sorting visualiser with a shared, anonymous contribution list and a small Python API.

## Project layout

- `/` — static HTML, CSS and JavaScript; deploy the repository root to GitHub Pages.
- `backend/` — Flask API; deployed to Render.

## Run locally

1. Open a terminal in `backend/`.
2. Create and activate a virtual environment, then install dependencies:

   ```bash
   python -m venv .venv
   # Windows:
   .venv\\Scripts\\activate
   # macOS/Linux:
   source .venv/bin/activate
   pip install -r requirements.txt
   python app.py
   ```

3. Set the `DATABASE_URL` environment variable to your PostgreSQL connection string before starting the API.
4. The hosted frontend is configured to use the deployed Render API. For local development, temporarily set `API_BASE` in `app.js` to `http://127.0.0.1:5000`.
5. Open `index.html` in a browser.

## Deploy the API to Render

1. Create or open the `bogosort-lab-api` web service in Render.
2. Ensure the service uses `backend/` as its root directory and installs `requirements.txt`.
3. Add an environment variable named `DATABASE_URL` containing the Neon PostgreSQL connection string. Keep this secret; do not commit it to GitHub or expose it to the frontend.
4. Deploy the service.

The API exposes `/` and `/api/health` health endpoints.

## Create the PostgreSQL table

Run this once in the Neon SQL Editor:

```sql
CREATE TABLE contributions (
    client_id TEXT PRIMARY KEY,
    best_array JSONB NOT NULL,
    best_percent NUMERIC(5,2) NOT NULL,
    attempts BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT valid_percent
        CHECK (best_percent >= 0 AND best_percent <= 100),
    CONSTRAINT valid_attempts
        CHECK (attempts >= 0),
    CONSTRAINT valid_array
        CHECK (jsonb_typeof(best_array) = 'array')
);

CREATE INDEX contributions_updated_at_idx
ON contributions (updated_at DESC);
```

## Deploy the frontend to GitHub Pages

1. Open the repository **Settings → Pages**.
2. Under **Build and deployment**, choose **Deploy from a branch**.
3. Select `main` and `/(root)`, then save.
4. GitHub Pages will publish the site at `https://<username>.github.io/<repository>/`.

## Shared contributions

- Each browser/device receives a random anonymous ID stored in its local browser storage.
- The browser tracks its best observed array by percentage of values in their correct sorted positions.
- A new personal best is submitted as soon as it reaches 60% or higher.
- The current best is also submitted every five seconds while a sort is running.
- The API validates and scores arrays server-side, then stores one best contribution per browser/device in PostgreSQL.
- A better percentage replaces the previous best; ties replace it only when the attempt count is lower.
- The API returns the shared list length after each contribution.
- Contributions persist across Render restarts and redeployments because they are stored in Neon PostgreSQL.

## Prototype safety limits

The API deliberately keeps the workload small:

- Maximum array length: 7 unique integers.
- Maximum attempts per job: 100,000.
- Maximum runtime per job: 8 seconds.
- One active sort job at a time.

This is a learning/demo project, not a hardened multi-user production service.
