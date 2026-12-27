# Bogosort Lab

A deliberately inefficient sorting visualiser with a static web frontend and a small Python API.

## Project layout

- `frontend/` — static HTML, CSS and JavaScript; deploy this folder to Cloudflare Pages.
- `backend/` — Flask API; deploy this folder to Render.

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

3. Keep `API_BASE` in `frontend/app.js` set to `http://127.0.0.1:5000` for local use.
4. Open `frontend/index.html` in a browser.

## Deploy the API to Render

1. Create a new **Blueprint** in Render and connect this repository.
2. Render should detect `backend/render.yaml`.
3. Deploy the service and copy its public URL.

The API exposes `/` and `/api/health` health endpoints.

## Deploy the frontend to Cloudflare Pages

1. Create a Pages project connected to this repository.
2. Set the project root directory to `frontend`.
3. No build command is required; the output directory is the project root.
4. After the Render API is live, update `API_BASE` in `frontend/app.js` to the Render service URL (without a trailing slash), then commit the change.
5. Set the Render environment variable `FRONTEND_ORIGIN` to the exact Cloudflare Pages origin, for example `https://your-project.pages.dev`.

## Prototype safety limits

The API deliberately keeps the workload small:

- Maximum array length: 7 unique integers.
- Maximum attempts per job: 100,000.
- Maximum runtime per job: 8 seconds.
- One active job at a time.

This is a learning/demo project, not a hardened multi-user production service.