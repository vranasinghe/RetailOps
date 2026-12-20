# Engineering review

Scope covers the Phase 19 working tree. Start with the [system, data flow, training, ER and deployment diagrams](../diagrams/IMPLEMENTED.md).

Boundary | Evidence and decision | Remaining risk
---|---|---
Domain and services | Replenishment inputs, FEFO simulation, search and portfolio allocation live separately. The Phase 18 harness reuses assess. Keep deterministic calculations free of HTTP. | Scenario planning and realized replay intentionally differ in terminal accounting. Test both.
Dependency inversion | create_app accepts registry, tracking and orchestration gateways. Tests substitute failures. SQLAlchemy sessions belong at the API edge. | Several v1 handlers still own queries and transactions. Extract a service when a second caller needs the same transaction.
Persistence | DatasetCatalog and PipelineStore isolate SQLite state. Forecast claims use attempt fencing. Application rows use Alembic. | SQLite and PostgreSQL have different concurrency behavior. Registry alias, cache and deployment history lack a distributed transaction.
Configuration | Typed settings and separate VM secrets isolate environments. Deployment policy and monitoring thresholds live in versioned configuration. | A local default is inappropriate at public ingress. Keep single-writer operations and require explicit secure environment.
Errors and logs | Sanitized validation, status codes, request IDs and restricted pipeline logs limit disclosure. The schema now describes validation errors. | A log filter cannot prove absence of secrets. Check structured output on integration failure.
Duplication and testability | A real cache collision existed between overview limit 1 and catalog limit 10 at offset zero. Both keys now include page size. The schema and replay are generated, with exact match tests. | The generated client payloads need regeneration after changes. Many API responses are typed broadly.
Maintainability | Keep one application and explicit service interfaces. Avoid a generic repository over unrelated stores. | Isolate future model release reconciliation and split growing v1 handlers with contract tests. Browser replay uses static data for safe public demonstrations.

Supplier terms belong to the simulated replenishment plan. There is no live supplier master, automated purchasing integration or real-time inventory feed. Refresh requests only refetch active API queries. The Business Impact view is a versioned snapshot.