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

## Live research views

- **Asteroid Explorer** queries `GET /api/v1/objects/{designation}` and displays the SBDB identity, physical parameters, orbital elements, and source response metadata.
- **Orbit Visualizer** draws a schematic 2D ellipse from the most recently loaded SBDB semi-major axis, eccentricity, longitude of ascending node, and argument of perihelion. The Earth reference ring and object ellipse are illustrative geometry, not a scaled ephemeris or 3D orbit reconstruction.
- **Approach Timeline** presents the current live CAD response in chronological order.
- **Data Sources** displays the backend's configured JPL source references and documentation links.
- **Analytics Studio** reports the experimental orbit-class model's actual lifecycle status and validation gates; it does not imply a trained production model.
- Missing source fields are shown as unavailable; the interface does not fabricate measurements.

The frontend does not calculate orbital propagation, collision probabilities, or risk scores. Scientific values must come from source-attributed API responses.
