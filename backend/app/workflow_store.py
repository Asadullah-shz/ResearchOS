"""Persistent workflow state, event log, leases, and immutable checkpoints."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app import store


def _decode_run(row):
    if not row:
        return None
    item = dict(row)
    item["result"] = json.loads(item.pop("result_json"))
    return item


def create_run(project_id: str, user_id: str, plan_id: str, plan_version: int, query: str, provider: str) -> dict:
    ident = str(uuid4())
    stamp = store.now()
    with store._lock, store.connect() as db:
        db.execute(
            """INSERT INTO research_workflow_runs
            (id,project_id,plan_id,plan_version,workflow_type,query,provider,status,current_stage,progress,attempt,max_attempts,result_json,created_by,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ident, project_id, plan_id, plan_version, "research_literature_pipeline", query, provider,
             "queued", "literature_discovery", 0, 0, 3, "{}", user_id, stamp, stamp),
        )
        append_event(db, ident, "workflow_queued", "literature_discovery", {"plan_id": plan_id, "plan_version": plan_version})
    return get_run(project_id, ident)


def append_event(db, workflow_id: str, event_type: str, stage: str, payload: dict) -> None:
    db.execute(
        "INSERT INTO research_workflow_events (id,workflow_id,event_type,stage,payload_json,created_at) VALUES (?,?,?,?,?,?)",
        (str(uuid4()), workflow_id, event_type, stage, json.dumps(payload, ensure_ascii=False, sort_keys=True), store.now()),
    )


def add_event(workflow_id: str, event_type: str, stage: str, payload: dict) -> None:
    with store._lock, store.connect() as db:
        append_event(db, workflow_id, event_type, stage, payload)


def save_checkpoint(workflow_id: str, stage: str, key: str, payload: dict) -> dict:
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    ident, stamp = str(uuid4()), store.now()
    with store._lock, store.connect() as db:
        db.execute(
            """INSERT INTO research_workflow_checkpoints
            (id,workflow_id,stage,checkpoint_key,payload_json,payload_sha256,created_at)
            VALUES (?,?,?,?,?,?,?) ON CONFLICT(workflow_id,stage,checkpoint_key) DO NOTHING""",
            (ident, workflow_id, stage, key, serialized, digest, stamp),
        )
        row = db.execute(
            "SELECT * FROM research_workflow_checkpoints WHERE workflow_id=? AND stage=? AND checkpoint_key=?",
            (workflow_id, stage, key),
        ).fetchone()
        return checkpoint_dict(row)


def checkpoint_dict(row) -> dict:
    item = dict(row)
    serialized = item.pop("payload_json")
    item["payload"] = json.loads(serialized)
    canonical = json.dumps(item["payload"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    actual_digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if actual_digest != item["payload_sha256"]:
        raise RuntimeError("Workflow checkpoint integrity verification failed")
    return item


def get_checkpoint(workflow_id: str, stage: str, key: str = "result") -> dict | None:
    with store.connect() as db:
        row = db.execute(
            "SELECT * FROM research_workflow_checkpoints WHERE workflow_id=? AND stage=? AND checkpoint_key=?",
            (workflow_id, stage, key),
        ).fetchone()
        return checkpoint_dict(row) if row else None


def list_checkpoints(workflow_id: str) -> list[dict]:
    with store.connect() as db:
        rows = db.execute(
            "SELECT * FROM research_workflow_checkpoints WHERE workflow_id=? ORDER BY created_at,stage",
            (workflow_id,),
        )
        return [checkpoint_dict(row) for row in rows]


def list_events(workflow_id: str) -> list[dict]:
    with store.connect() as db:
        rows = db.execute(
            "SELECT * FROM research_workflow_events WHERE workflow_id=? ORDER BY created_at,id",
            (workflow_id,),
        )
        return [{**dict(row), "payload": json.loads(row["payload_json"])} for row in rows]


def get_run(project_id: str, workflow_id: str) -> dict | None:
    with store.connect() as db:
        row = db.execute(
            "SELECT * FROM research_workflow_runs WHERE project_id=? AND id=?",
            (project_id, workflow_id),
        ).fetchone()
        return _decode_run(row)


def list_runs(project_id: str) -> list[dict]:
    with store.connect() as db:
        rows = db.execute(
            "SELECT * FROM research_workflow_runs WHERE project_id=? ORDER BY created_at DESC",
            (project_id,),
        )
        return [_decode_run(row) for row in rows]


def claim_next(worker_id: str, lease_seconds: int = 900) -> dict | None:
    """Claim one queued or lease-expired run using a conditional update."""
    now_dt = datetime.now(timezone.utc)
    stamp = now_dt.isoformat()
    expiry = (now_dt + timedelta(seconds=lease_seconds)).isoformat()
    with store._lock, store.connect() as db:
        candidate = db.execute(
            """SELECT id FROM research_workflow_runs
            WHERE (status='queued' AND (lease_expires_at IS NULL OR lease_expires_at < ?)) OR (status='running' AND lease_expires_at < ?)
            ORDER BY created_at LIMIT 1""",
            (stamp, stamp),
        ).fetchone()
        if not candidate:
            return None
        cursor = db.execute(
            """UPDATE research_workflow_runs
            SET status='running', lease_owner=?, lease_expires_at=?, attempt=attempt+1,
                started_at=COALESCE(started_at,?), updated_at=?
            WHERE id=? AND ((status='queued' AND (lease_expires_at IS NULL OR lease_expires_at < ?)) OR (status='running' AND lease_expires_at < ?))""",
            (worker_id, expiry, stamp, stamp, candidate["id"], stamp, stamp),
        )
        if cursor.rowcount != 1:
            return None
        append_event(db, candidate["id"], "worker_claimed", "literature_discovery", {"worker_id": worker_id, "lease_expires_at": expiry})
        row = db.execute("SELECT * FROM research_workflow_runs WHERE id=?", (candidate["id"],)).fetchone()
        return _decode_run(row)


def update_run(workflow_id: str, *, status: str | None = None, stage: str | None = None,
               progress: int | None = None, result: dict | None = None,
               last_error: str | None = None, clear_lease: bool = False,
               finished: bool = False, retry_delay_seconds: int | None = None,
               expected_status: str | None = None, lease_owner: str | None = None,
               event_type: str | None = None, event_stage: str | None = None,
               event_payload: dict | None = None) -> bool:
    fields, values = ["updated_at=?"], [store.now()]
    if status is not None:
        fields.append("status=?"); values.append(status)
    if stage is not None:
        fields.append("current_stage=?"); values.append(stage)
    if progress is not None:
        fields.append("progress=?"); values.append(progress)
    if result is not None:
        fields.append("result_json=?"); values.append(json.dumps(result, ensure_ascii=False))
    if last_error is not None:
        fields.append("last_error=?"); values.append(last_error[:4000])
    if clear_lease:
        fields.extend(["lease_owner=NULL", "lease_expires_at=NULL"])
    if retry_delay_seconds is not None:
        fields.append("lease_expires_at=?")
        values.append((datetime.now(timezone.utc) + timedelta(seconds=retry_delay_seconds)).isoformat())
    if finished:
        fields.append("finished_at=?"); values.append(store.now())
    values.append(workflow_id)
    where = "id=?"
    if expected_status is not None:
        where += " AND status=?"
        values.append(expected_status)
    if lease_owner is not None:
        where += " AND lease_owner=?"
        values.append(lease_owner)
    with store._lock, store.connect() as db:
        cursor = db.execute(f"UPDATE research_workflow_runs SET {', '.join(fields)} WHERE {where}", values)
        if cursor.rowcount == 1 and event_type:
            append_event(db, workflow_id, event_type, event_stage or stage or "unknown", event_payload or {})
        return cursor.rowcount == 1


def cancel_run(project_id: str, workflow_id: str) -> dict | None:
    stamp = store.now()
    with store._lock, store.connect() as db:
        row = db.execute(
            "SELECT status,current_stage FROM research_workflow_runs WHERE id=? AND project_id=?",
            (workflow_id, project_id),
        ).fetchone()
        if not row:
            return None
        if row["status"] in {"completed", "cancelled", "rejected"}:
            raise ValueError("A terminal workflow cannot be cancelled")
        db.execute(
            """UPDATE research_workflow_runs SET status='cancelled',lease_owner=NULL,lease_expires_at=NULL,
            updated_at=?,finished_at=? WHERE id=? AND project_id=?""",
            (stamp, stamp, workflow_id, project_id),
        )
        append_event(db, workflow_id, "workflow_cancelled", row["current_stage"], {})
    return get_run(project_id, workflow_id)


def retry_run(project_id: str, workflow_id: str) -> dict | None:
    stamp = store.now()
    with store._lock, store.connect() as db:
        row = db.execute(
            "SELECT status,current_stage,attempt,max_attempts FROM research_workflow_runs WHERE id=? AND project_id=?",
            (workflow_id, project_id),
        ).fetchone()
        if not row:
            return None
        if row["status"] != "failed":
            raise ValueError("Only failed workflows can be retried")
        db.execute(
            """UPDATE research_workflow_runs SET status='queued',attempt=0,lease_owner=NULL,lease_expires_at=NULL,
            last_error='',updated_at=?,finished_at=NULL WHERE id=? AND project_id=?""",
            (stamp, workflow_id, project_id),
        )
        append_event(db, workflow_id, "workflow_requeued", row["current_stage"], {"previous_attempts": row["attempt"]})
    return get_run(project_id, workflow_id)


def decide_run(project_id: str, workflow_id: str, user_id: str, decision: str, rationale: str) -> dict | None:
    snapshot = get_run(project_id, workflow_id)
    if not snapshot:
        return None
    checkpoint = get_checkpoint(workflow_id, "literature_discovery")
    if not checkpoint:
        raise ValueError("The literature discovery checkpoint is missing; approval cannot be recorded")
    with store.connect() as db:
        unresolved = db.execute(
            "SELECT COUNT(*) AS total FROM research_literature_candidates WHERE workflow_id=? AND screening_status IN ('awaiting_researcher_screening','uncertain')",
            (workflow_id,),
        ).fetchone()["total"]
    if unresolved:
        raise ValueError(f"{unresolved} literature candidate(s) still require screening or full-text review")
    canonical_result = json.dumps(snapshot["result"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    result_digest = hashlib.sha256(canonical_result.encode("utf-8")).hexdigest()
    if result_digest != checkpoint["payload_sha256"]:
        raise ValueError("The workflow result no longer matches its immutable checkpoint")
    stamp = store.now()
    with store._lock, store.connect() as db:
        row = db.execute(
            "SELECT status,current_stage,progress FROM research_workflow_runs WHERE id=? AND project_id=?",
            (workflow_id, project_id),
        ).fetchone()
        if not row:
            return None
        if row["status"] != "awaiting_approval":
            raise ValueError("Workflow is not waiting for a researcher approval")
        next_status = "completed" if decision == "approved" else "needs_changes" if decision == "changes_requested" else "rejected"
        next_stage = "completed" if decision == "approved" else "researcher_review"
        next_progress = 100 if decision == "approved" else row["progress"]
        db.execute(
            """UPDATE research_workflow_runs SET status=?,current_stage=?,progress=?,last_error=?,
            updated_at=?,finished_at=?,lease_owner=NULL,lease_expires_at=NULL
            WHERE id=? AND project_id=? AND status='awaiting_approval'""",
            (next_status, next_stage, next_progress, rationale[:4000], stamp, stamp, workflow_id, project_id),
        )
        append_event(db, workflow_id, "researcher_decision", next_stage, {"decision": decision, "rationale": rationale, "decided_by": user_id, "checkpoint_sha256": checkpoint["payload_sha256"]})
    return get_run(project_id, workflow_id)


def persist_literature_candidates(workflow_id: str, candidates: list[dict]) -> int:
    stamp = store.now()
    rows = []
    for candidate in candidates:
        provider = candidate.get("provider") or "unknown"
        provider_id = str(candidate.get("provider_id") or candidate.get("doi") or candidate.get("title") or "unknown")
        identity = f"{provider}:{provider_id}".casefold()
        candidate_key = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        rows.append((
            str(uuid4()), workflow_id, candidate_key, provider, provider_id,
            candidate.get("doi"), candidate.get("title") or "Untitled candidate",
            json.dumps(candidate, ensure_ascii=False, sort_keys=True),
            float(candidate.get("relevance_score") or 0),
            "awaiting_researcher_screening", "", None, stamp, stamp,
        ))
    with store._lock, store.connect() as db:
        db.executemany(
            """INSERT INTO research_literature_candidates
            (id,workflow_id,candidate_key,provider,provider_id,doi,title,metadata_json,relevance_score,
             screening_status,rationale,decided_by,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(workflow_id,candidate_key) DO NOTHING""",
            rows,
        )
        count = db.execute(
            "SELECT COUNT(*) AS total FROM research_literature_candidates WHERE workflow_id=?",
            (workflow_id,),
        ).fetchone()["total"]
        append_event(db, workflow_id, "literature_candidates_persisted", "literature_screening", {"candidate_count": count})
    return int(count)


def list_literature_candidates(project_id: str, workflow_id: str) -> list[dict]:
    with store.connect() as db:
        rows = db.execute(
            """SELECT c.* FROM research_literature_candidates c
            JOIN research_workflow_runs r ON r.id=c.workflow_id
            WHERE r.project_id=? AND c.workflow_id=?
            ORDER BY c.relevance_score DESC,c.title""",
            (project_id, workflow_id),
        )
        output = []
        for row in rows:
            item = dict(row)
            item["metadata"] = json.loads(item.pop("metadata_json"))
            output.append(item)
        return output


def decide_literature_candidate(project_id: str, workflow_id: str, candidate_id: str,
                                user_id: str, decision: str, rationale: str) -> dict | None:
    stamp = store.now()
    with store._lock, store.connect() as db:
        run = db.execute(
            "SELECT status FROM research_workflow_runs WHERE id=? AND project_id=?",
            (workflow_id, project_id),
        ).fetchone()
        if not run:
            return None
        if run["status"] != "awaiting_approval":
            raise ValueError("Literature candidates can only be screened while the workflow awaits researcher review")
        row = db.execute(
            "SELECT * FROM research_literature_candidates WHERE id=? AND workflow_id=?",
            (candidate_id, workflow_id),
        ).fetchone()
        if not row:
            return None
        db.execute(
            """UPDATE research_literature_candidates SET screening_status=?,rationale=?,decided_by=?,updated_at=?
            WHERE id=? AND workflow_id=?""",
            (decision, rationale, user_id, stamp, candidate_id, workflow_id),
        )
        append_event(db, workflow_id, "candidate_screened", "literature_screening",
                     {"candidate_id": candidate_id, "decision": decision, "rationale": rationale, "decided_by": user_id})
        saved = db.execute("SELECT * FROM research_literature_candidates WHERE id=?", (candidate_id,)).fetchone()
        item = dict(saved)
        item["metadata"] = json.loads(item.pop("metadata_json"))
        return item
