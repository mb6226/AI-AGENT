import os
import uuid

import psycopg
import pytest


@pytest.fixture(scope="session", autouse=True)
def provision_test_identities():
    admin_dsn = os.environ["DATABASE_URL"]
    runtime_user = os.environ.get("PM_TEST_RUNTIME_USER", "pm_runtime_test")
    verifier_user = os.environ.get("PM_TEST_VERIFIER_USER", "pm_verifier_test")
    other_user = os.environ.get("PM_TEST_OTHER_USER", "pm_runtime_other")
    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        for role, password, capability in (
            (runtime_user, "runtime-test-password", "pm_runtime"),
            (verifier_user, "verifier-test-password", "pm_verifier"),
            (other_user, "other-test-password", "pm_runtime"),
        ):
            conn.execute(
                f"""DO $$ BEGIN
                    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='{role}') THEN
                        CREATE ROLE {role} LOGIN PASSWORD '{password}' IN ROLE {capability};
                    END IF;
                END $$;"""
            )
        with conn.transaction():
            conn.execute("SET LOCAL ROLE pm_migrator")
            users = {}
            for role, kind in ((runtime_user, "RUNTIME"), (verifier_user, "VERIFIER"),
                               (other_user, "RUNTIME")):
                user_id = uuid.uuid4()
                conn.execute(
                    "INSERT INTO pm.app_users(id,oidc_issuer,oidc_subject) VALUES(%s,%s,%s)",
                    (user_id, "https://tests.invalid", role),
                )
                conn.execute(
                    """INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
                       VALUES(%s,%s,%s)""",
                    (role, user_id, kind),
                )
                users[role] = user_id
    os.environ["PM_RUNTIME_DSN"] = admin_dsn.replace("postgres:postgres@", f"{runtime_user}:runtime-test-password@")
    os.environ["PM_VERIFIER_DSN"] = admin_dsn.replace("postgres:postgres@", f"{verifier_user}:verifier-test-password@")
    os.environ["PM_OTHER_DSN"] = admin_dsn.replace("postgres:postgres@", f"{other_user}:other-test-password@")
    yield users
