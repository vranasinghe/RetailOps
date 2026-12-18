# RetailOps API guide

Use [/docs](http://127.0.0.1:8000/docs) or [/openapi.json](http://127.0.0.1:8000/openapi.json) on the local server. The [checked-in contract](api/openapi.json) describes 46 operations and their parameters, request bodies, security and media types. Some responses use open dictionaries. Consumers should tolerate additional fields.

For POST /api/v1/forecast-series, refresh=true always runs prediction. A process can reuse prepared features for the same dataset, origin, selectors, horizons, feature pipeline and model version. The response cached flag describes result reuse only. Publish a new dataset version when changing source data. Ambiguous Origin, Content-Type or X-CSRF-Token headers and conflicting request framing return HTTP 400.

## One complete read-only session

Start the migrated demo in [README](../README.md). Use one PowerShell session so the HttpOnly cookie stays in memory.

```powershell
$root = 'http://127.0.0.1:8000/api/v1'
$session = Invoke-RestMethod -Method Post -Uri "$root/auth/demo" -SessionVariable jar
Invoke-RestMethod "$root/auth/me" -WebSession $jar
Invoke-RestMethod "$root/datasets?offset=0&limit=10" -WebSession $jar
Invoke-RestMethod -Method Post -Uri "$root/auth/logout" -WebSession $jar -Headers @{'x-csrf-token'=$session.csrf_token}
```

The identity response is `{"username":"visitor","role":"viewer"}`. A fresh empty catalog returns `{"items":[],"total":0,"offset":0,"limit":10}`. Demo login is available only when enabled. For an operator use POST /api/v1/auth/login with a JSON body such as `{"username":"operator","password":"<local secret>"}`. Login returns username, role and csrf_token. Keep the session cookie and send the token as x-csrf-token on authenticated mutations. Never log either credential. See [roles](security/PERMISSIONS.md).

## Submit and read a forecast

An authorized analyst, ML engineer or administrator with a trainable dataset and approved model can POST /api/v1/forecasts using application/json. Replace sample identifiers with catalog values and choose an origin with available history.

```json
{"dataset_version":"example","origin":"2023-01-27","products":["FOODS_1_003"],"stores":["TX_1"],"horizons":[7,14,28]}
```

A 202 response includes a job id and status. Poll GET /api/v1/forecasts/{job_id}?limit=48&offset=0 until terminal. Read completed rows using has_more. CSV export uses GET /api/v1/forecasts/{job_id}/export. Dataset IDs are 1 to 64 characters. Origins use YYYY-MM-DD. Limit the request to three horizons, 500 products, 100 stores and 50 categories. Job responses contain point predictions. The console's synthetic replay is independent.

Offset starts at zero. Users, audits, datasets and job rows default to 50 with a maximum of 200. Products cap at 100. Check the individual schema for routes without pagination. Catalog pages provide items and total. Do not infer a total from an incomplete page.

With the database configured, invalid login JSON such as {} returns 422 and `{"detail":{"code":"invalid_input","detail":"check request fields and values"}}`. Missing login returns 401, role or CSRF violations 403, absent records 404, conflicts 409, oversized requests 413, throttling 429 and unavailable dependencies 503. A missing DB can preempt validation. Check HTTP status before parsing the error body.

Product routes use /api/v1. Keep additive optional changes compatible. Introduce a separate version for incompatible request or response changes and migrate clients before retirement. Health, metrics and legacy pipeline diagnostics remain unversioned.