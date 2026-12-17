# NEO Analytics Dashboard

React + TypeScript + Vite dashboard foundation. The current screen is a visual prototype: metric cards, catalog rows, and chart series are explicitly illustrative, not live scientific observations. The API health indicator calls the FastAPI backend.

## Run locally

```bash
npm install
npm run dev
```

Run the backend separately on `http://127.0.0.1:8000`, for example with `uvicorn neo_api.backend.app:app --reload` from the project directory. Vite proxies `/api` requests to that local backend. For a different API origin, set `VITE_NEO_API_URL` in a local `.env.local` file and configure backend CORS.

## Build

```bash
npm run build
```

The frontend does not calculate orbital elements, collision probabilities, or risk scores. Scientific values must come from source-attributed API responses.
