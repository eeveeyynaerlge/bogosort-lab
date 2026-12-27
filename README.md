# Bogosort Lab

A deliberately inefficient sorting visualiser with a static web frontend and a small Python API.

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

The frontend calls the Render API over HTTPS. The backend's `FRONTEND_ORIGIN` setting can be restricted to the exact GitHub Pages origin if desired.

## Prototype safety limits

The API deliberately keeps the workload small:

- Maximum array length: 7 unique integers.
- Maximum attempts per job: 100,000.
- Maximum runtime per job: 8 seconds.
- One active job at a time.

This is a learning/demo project, not a hardened multi-user production service.
