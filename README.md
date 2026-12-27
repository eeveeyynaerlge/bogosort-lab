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

3. The hosted frontend is configured to use the deployed Render API. For local development, temporarily set `API_BASE` in `app.js` to `http://127.0.0.1:5000`.
4. Open `index.html` in a browser.

## Deploy the API to Render

1. Create a new **Blueprint** in Render and connect this repository.
2. Render should detect `backend/render.yaml`.
3. Deploy the service and copy its public URL.

The API exposes `/` and `/api/health` health endpoints.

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
- The API keeps one best contribution per browser/device and responds with the shared list length.
- The shared list is currently held in the Render process memory. It is shared between visitors while that process is running, but it resets when Render restarts or redeploys. A persistent database is needed for permanent history.

## Prototype safety limits

The API deliberately keeps the workload small:

- Maximum array length: 7 unique integers.
- Maximum attempts per job: 100,000.
- Maximum runtime per job: 8 seconds.
- One active sort job at a time.

This is a learning/demo project, not a hardened multi-user production service.
