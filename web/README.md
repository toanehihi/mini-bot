# MiniBot Web

React + TypeScript chat demo for the FastAPI assistant. Uses native `fetch`; no
Gemini key is sent to the browser.

## Run locally

Start the API from the project root, with its `.env` configured:

```powershell
uv run uvicorn api:app --reload
```

In a second terminal:

```powershell
cd web
npm ci
npm run dev
```

Open **http://127.0.0.1:5173**. Vite proxies `/api/ask` to
`http://127.0.0.1:8000/ask`, avoiding cross-origin requests in development.
To use another local backend, set `API_PROXY_TARGET` before starting Vite.

The browser submits `{ "question": "..." }` and renders the returned
`answer` and `sources`. Requests are independent: the API does not receive the
previous conversation. New conversation clears the browser session; it does not
delete remote documents. Cancelling in the browser does not guarantee that a
server-side Gemini request stops.

## Build

```powershell
npm run build
```

This runs strict TypeScript checks and outputs static files to `dist/`.
For production, configure your hosting/reverse proxy to forward `/api/ask` to
FastAPI's `/ask`. Vite's development proxy is not included in the built files.
Add authentication and rate limiting before exposing the paid API publicly.
Never put a Gemini key in a `VITE_` environment variable.
