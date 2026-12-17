# NEO Analytics Dashboard

React + TypeScript + Vite dashboard foundation. The current screen is a visual prototype:
metric cards, catalog rows, and the chart series are explicitly illustrative, not live
scientific observations. The API health indicator calls the FastAPI backend.

## Run locally

```bash
npm install
npm run dev
```

Run the backend separately, then optionally set `VITE_NEO_API_URL` in a local
`.env.local` file when the API is hosted on a different origin. Configure the
backend's CORS policy for the frontend origin before connecting cross-origin.

## Build

```bash
npm run build
```

The frontend does not calculate orbital elements, collision probabilities, or
risk scores. Scientific values must come from source-attributed API responses.
