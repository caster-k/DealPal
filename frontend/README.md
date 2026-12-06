# DealPal frontend

React + TypeScript, initialized with the exact Vite command from `../prompt.md`.
See [the project README](../README.md) for database/backend setup and verification.

```sh
npm ci
npm run dev
npm test
npm run build
```

Vite forwards `/api` to `http://127.0.0.1:8000`. All displayed records come from the
backend. The UI never substitutes fixtures for a failed API request.
