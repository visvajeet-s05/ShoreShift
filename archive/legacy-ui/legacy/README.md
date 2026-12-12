# Legacy frontend (superseded)

These screens belong to the earlier Express + R-Plumber prototype. They call a
different API (`getOverview`, `getImages`, `computeNdwi`, `buildReliabilityMap`,
`getDemoDataset`, …) that **no longer exists**. The operational backend is the
FastAPI service in `backend/`, and the operational screens live in `src/pages/`.

They are kept for historical reference only:

- `tsconfig.json` excludes `src/legacy`, so they are never type-checked.
- `vite` never bundles them because nothing imports them from `src/main.tsx`.
- They contain a DEMO dataset branch. **Do not** re-enable or import them into
  the operational application: demo/synthetic results must never be presented
  as observations.

If a capability is needed again (e.g. a reference-shoreline upload screen),
re-implement it against the FastAPI contract in `src/api/client.ts`.
