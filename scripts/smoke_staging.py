"""Exercise a fresh private Compose project using already-built local images."""

import os
import secrets
import subprocess
from pathlib import Path

PROBE = """
import os
import httpx
import psycopg
import sys

with psycopg.connect(os.environ['RETAILOPS_DATABASE_URL']) as db:
    result = db.execute('''
        SELECT current_user, rolsuper, rolcreatedb, rolcreaterole,
               has_schema_privilege('public', 'CREATE'),
               has_table_privilege('alembic_version', 'UPDATE'),
               has_table_privilege('audit_events', 'UPDATE'),
               has_table_privilege('audit_events', 'DELETE')
        FROM pg_roles WHERE rolname = current_user
    ''').fetchone()
    if result != ('retailops_app',) + (False,) * 7:
        raise RuntimeError('unsafe database privileges')

    has_sessions = db.execute('SELECT EXISTS(SELECT 1 FROM sessions)').fetchone()[0]
    if sys.argv[1] == 'recovered' and not has_sessions:
        raise RuntimeError('missing previous session after API recreation')

with httpx.Client(base_url='http://127.0.0.1:8000', trust_env=False, timeout=10) as client:
    if client.get('/health/ready').raise_for_status().json()['checks']['database'] != 'ok':
        raise RuntimeError('database not ready')
    if client.get('/api/v1/users').status_code != 401:
        raise RuntimeError('anonymous access')
    credentials = dict(username='smoke', password=os.environ['RETAILOPS_ADMIN_PASSWORD'])
    if client.post('/api/v1/auth/login', json=credentials,
                   headers={'origin':'https://invalid.example'}).status_code != 403:
        raise RuntimeError('unexpected origin permitted')
    response = client.post('/api/v1/auth/login', json=credentials).raise_for_status()
    flags = response.headers['set-cookie'].lower()
    if 'secure' not in flags or 'httponly' not in flags or not response.json()['csrf_token']:
        raise RuntimeError('session protections missing')
    client.get('http://web:3000/login').raise_for_status()
print('Verified database privileges, readiness, anonymous denial, origin, session and web')
"""


def main() -> None:
    project = "retailops-smoke-" + secrets.token_hex(8)
    env = os.environ.copy()
    for name in ("MIGRATION_PASSWORD", "APP_PASSWORD", "SMOKE_PASSWORD"):
        env[name] = secrets.token_hex(24)

    def compose(*args: str) -> None:
        subprocess.run(  # noqa: S603 - fixed project file and commands
            ["docker", "compose", "-p", project, "-f", "infrastructure/compose.smoke.yaml", *args],
            env=env,
            cwd=Path(__file__).resolve().parents[1],
            check=True,
            timeout=330,
        )

    compose("config", "--quiet")
    try:
        compose("up", "-d", "--wait", "--wait-timeout", "280")
        compose("exec", "-T", "api", "python", "-c", PROBE, "initial")
        compose(
            "up", "-d", "--no-deps", "--force-recreate", "--wait", "--wait-timeout", "90", "api"
        )
        compose("exec", "-T", "api", "python", "-c", PROBE, "recovered")
    finally:
        compose("down", "--volumes")


if __name__ == "__main__":
    main()
