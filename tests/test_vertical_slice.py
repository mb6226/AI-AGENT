import uuid

import pytest

from project_manager import ProjectManagerService


def test_project_memory_session_snapshot_and_replay(provision_test_identities):
    svc = ProjectManagerService()
    key = "project-create-" + str(uuid.uuid4())
    slug = "memory-" + uuid.uuid4().hex[:12]
    created = svc.create_project("Persistent Memory", slug,
                                 "integration test", key)
    replay = svc.create_project("Persistent Memory", slug,
                                "integration test", key)
    assert replay["project_id"] == created["project_id"]
    project_id = uuid.UUID(created["project_id"])
    memory = svc.get_project_memory(project_id)
    assert memory is not None
    assert len(memory["events"]) == 1
    assert memory["events"][0]["event_type"] == "PROJECT_CREATED"

    session = svc.create_session(project_id, expected_sequence=1,
                                 idempotency_key="session-" + uuid.uuid4().hex)
    recovered = svc.recover_session(project_id, uuid.UUID(session["session_id"]))
    assert recovered is not None
    assert recovered["state_json"]["memory_sequence"] == 1
    assert recovered["snapshot_id"] == uuid.UUID(session["snapshot_id"])


def test_task_decision_and_project_update_are_evented(provision_test_identities):
    svc = ProjectManagerService()
    project = svc.create_project("Work", "work-" + uuid.uuid4().hex[:12],
                                 idempotency_key="p-" + uuid.uuid4().hex)
    pid = uuid.UUID(project["project_id"])
    task = svc.create_task(pid, "Build integration", expected_sequence=1,
                           idempotency_key="t-" + uuid.uuid4().hex)
    decision = svc.create_decision(pid, "Use PostgreSQL", "Transactional memory",
                                   expected_sequence=2, idempotency_key="d-" + uuid.uuid4().hex)
    updated = svc.update_project(pid, expected_version=1, name="Work updated",
                                 description="Persistent", idempotency_key="u-" + uuid.uuid4().hex)
    assert task["version"] == 1
    assert decision["version"] == 1
    assert updated["version"] == 2
    assert updated["project_sequence"] == 4
    assert len(svc.get_project_memory(pid)["events"]) == 4


def test_evidence_verification_idempotency_and_task_completion(provision_test_identities):
    svc = ProjectManagerService()
    project = svc.create_project("Evidence", "evidence-" + uuid.uuid4().hex[:12],
                                 idempotency_key="p-" + uuid.uuid4().hex)
    pid = uuid.UUID(project["project_id"])
    task = svc.create_task(pid, "Deliver", expected_sequence=1,
                           idempotency_key="t-" + uuid.uuid4().hex)
    evidence = svc.register_evidence(pid, "COMPLETION_PROOF", "CI evidence", None,
                                     expected_sequence=2, idempotency_key="e-" + uuid.uuid4().hex)
    eid = uuid.UUID(evidence["evidence_id"])
    verify_key = "v-" + uuid.uuid4().hex
    verified = svc.verify_evidence(pid, eid, expected_sequence=3,
                                   method="independent integration verifier",
                                   idempotency_key=verify_key)
    replay = svc.verify_evidence(pid, eid, expected_sequence=3,
                                 method="independent integration verifier",
                                 idempotency_key=verify_key)
    assert replay == verified
    started = svc.start_task(pid, uuid.UUID(task["task_id"]), expected_sequence=4,
                             idempotency_key="s-" + uuid.uuid4().hex)
    assert started["status"] == "IN_PROGRESS"
    completed = svc.complete_task(pid, uuid.UUID(task["task_id"]), eid,
                                  expected_sequence=5, idempotency_key="c-" + uuid.uuid4().hex)
    assert completed["version"] == 3


def test_project_membership_is_required(provision_test_identities):
    owner = ProjectManagerService()
    project = owner.create_project("Private", "private-" + uuid.uuid4().hex[:12],
                                   idempotency_key="p-" + uuid.uuid4().hex)
    outsider = ProjectManagerService(runtime_dsn=__import__("os").environ["PM_OTHER_DSN"])
    assert outsider.get_project_memory(uuid.UUID(project["project_id"])) is None



def test_idempotency_rejects_reused_key_with_different_payload(provision_test_identities):
    import psycopg

    svc = ProjectManagerService()
    key = "same-key-" + uuid.uuid4().hex
    slug = "idem-" + uuid.uuid4().hex[:12]
    svc.create_project("First payload", slug, "one", key)
    with pytest.raises(psycopg.errors.UniqueViolation):
        svc.create_project("Changed payload", slug, "two", key)


def test_runtime_cannot_read_internal_tables_or_forge_verification(provision_test_identities):
    import os
    import psycopg

    svc = ProjectManagerService()
    project = svc.create_project("Protected", "protected-" + uuid.uuid4().hex[:12],
                                 idempotency_key="p-" + uuid.uuid4().hex)
    pid = uuid.UUID(project["project_id"])
    evidence = svc.register_evidence(pid, "COMPLETION_PROOF", "Not yet verified", None,
                                     expected_sequence=1, idempotency_key="e-" + uuid.uuid4().hex)
    eid = uuid.UUID(evidence["evidence_id"])

    with psycopg.connect(os.environ["PM_RUNTIME_DSN"]) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM pm.database_identities")
    with psycopg.connect(os.environ["PM_RUNTIME_DSN"]) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM pm.idempotency_requests")
    with psycopg.connect(os.environ["PM_RUNTIME_DSN"]) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(
                "UPDATE pm.evidence SET verification_status='VERIFIED' WHERE id=%s",
                (eid,),
            )
    with psycopg.connect(os.environ["PM_VERIFIER_DSN"]) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(
                "UPDATE pm.evidence SET verification_status='VERIFIED' WHERE id=%s",
                (eid,),
            )
