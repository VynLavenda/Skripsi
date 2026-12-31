# SENTIMIND frontend

The existing React/Vite dashboard now consumes the FastAPI backend; it does not
fall back to generated sample metrics or a browser-only sentiment analyzer.

1. Copy `.env.example` to `.env.local` and set `VITE_API_BASE_URL` if the API is
   not at `http://127.0.0.1:8000/api`.
2. Install frontend packages with `npm ci`.
3. Start the frontend with `npm run dev`.
4. See [the backend setup guide](./backend/README.md) for backend startup,
   research-data paths, model inventory, and validation commands.
