# RetailOps console

Next.js App Router application for the ten operations pages. It reads the FastAPI process through same-origin rewrites. Start the API first, then:

```powershell
npm install
npm run dev
```

`RETAILOPS_API_ORIGIN` defaults to `http://127.0.0.1:8000`.

```powershell
npm test
npm run test:e2e
```

The browser tests use port 3010 and a disposable API on port 8010. They do not activate the MLflow champion.
