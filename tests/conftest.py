import os
import uuid

import psycopg
import pytest


@pytest.fixture(scope="session", autouse=True)
def provision_test_identities():
    """Provision stable test actors safely across repeated local test runs."""
    if os.environ.get("COMPOSE_ACCEPTANCE_MODE") == "1":
        # The Compose acceptance test provisions isolated identities in its own
        # project-scoped PostgreSQL cluster; do not attach the shared test DB fixture.
        yield {}
        return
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
            owner_user_id = uuid.uuid4()
            owner_user_id = conn.execute(
                """INSERT INTO pm.app_users(id,oidc_issuer,oidc_subject)
                   VALUES(%s,%s,%s)
                   ON CONFLICT (oidc_issuer,oidc_subject)
                   DO UPDATE SET oidc_subject=EXCLUDED.oidc_subject
                   RETURNING id""",
                (owner_user_id, "https://tests.invalid", runtime_user),
            ).fetchone()[0]
            # Runtime and verifier logins are separate capabilities for the
            # same authenticated actor; the verifier does not become a new
            # project member merely by having a database login.
            for role, user_id, kind in (
                (runtime_user, owner_user_id, "RUNTIME"),
                (verifier_user, owner_user_id, "VERIFIER"),
            ):
                conn.execute(
                    """INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
                       VALUES(%s,%s,%s)
                       ON CONFLICT (database_role)
                       DO UPDATE SET user_id=EXCLUDED.user_id,
                                     identity_kind=EXCLUDED.identity_kind""",
                    (role, user_id, kind),
                )
                users[role] = user_id
            other_user_id = uuid.uuid4()
            other_user_id = conn.execute(
                """INSERT INTO pm.app_users(id,oidc_issuer,oidc_subject)
                   VALUES(%s,%s,%s)
                   ON CONFLICT (oidc_issuer,oidc_subject)
                   DO UPDATE SET oidc_subject=EXCLUDED.oidc_subject
                   RETURNING id""",
                (other_user_id, "https://tests.invalid", other_user),
            ).fetchone()[0]
            conn.execute(
                """INSERT INTO pm.database_identities(database_role,user_id,identity_kind)
                   VALUES(%s,%s,'RUNTIME')
                   ON CONFLICT (database_role)
                   DO UPDATE SET user_id=EXCLUDED.user_id,
                                 identity_kind=EXCLUDED.identity_kind""",
                (other_user, other_user_id),
            )
            users[other_user] = other_user_id

    # Provision one explicit tenant for the existing single-user integration
    # fixture. The second actor is a tenant administrator but is not a Project
    # member, proving tenant administration is not content authorization.
    tenant_id = uuid.uuid4()
    with psycopg.connect(admin_dsn) as conn:
        conn.execute(
            """INSERT INTO pm.tenants(id,name,slug,status,created_by,updated_by)
               VALUES(%s,'Integration Test Tenant',%s,'ACTIVE',%s,%s)""",
            (tenant_id, "test-" + tenant_id.hex[:16], owner_user_id, owner_user_id),
        )
        conn.execute(
            """INSERT INTO pm.tenant_memberships
                 (tenant_id,user_id,role,status,created_by)
               VALUES(%s,%s,'TENANT_OWNER','ACTIVE',%s),
                     (%s,%s,'TENANT_ADMIN','ACTIVE',%s)""",
            (tenant_id, owner_user_id, owner_user_id,
             tenant_id, other_user_id, owner_user_id),
        )

    os.environ["PM_RUNTIME_DSN"] = admin_dsn.replace("postgres:postgres@", f"{runtime_user}:runtime-test-password@")
    os.environ["PM_VERIFIER_DSN"] = admin_dsn.replace("postgres:postgres@", f"{verifier_user}:verifier-test-password@")
    os.environ["PM_OTHER_DSN"] = admin_dsn.replace("postgres:postgres@", f"{other_user}:other-test-password@")
    yield users
