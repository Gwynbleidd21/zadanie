# Frontend

The weather dashboard, built with React, TypeScript, Vite and Tailwind.

## Running it

```bash
pnpm install
pnpm dev
```

The app runs on http://localhost:5173. Requests to `/api/*` (the backend's versioned API lives under `/api/v1`) are proxied to the backend on http://localhost:8000 (run it as described in [`backend/README.md`](../backend/README.md)). Set `VITE_API_BASE_URL` to point a production build at a different API.

```bash
pnpm lint
pnpm build
```
