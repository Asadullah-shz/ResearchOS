"""Run durable ResearchOS jobs outside API request lifetimes.

Start with: python -m app.workflow_worker --poll-seconds 5
"""
from __future__ import annotations

import argparse
import logging
import os
import socket
import time
from uuid import uuid4

from app import store
from app.literature_workflow import run_literature_review
from app.workflow_store import (
    add_event,
    claim_next,
    get_checkpoint,
    save_checkpoint,
    update_run,
)

logger = logging.getLogger("researchos.worker")


def process_one(worker_id: str) -> bool:
    run = claim_next(worker_id)
    if not run:
        return False

    workflow_id = run["id"]
    # A saved stage result is authoritative; after a worker crash, do not repeat it.
    checkpoint = get_checkpoint(workflow_id, "literature_discovery")
    if checkpoint:
        result = checkpoint["payload"]
    else:
        try:
            plan = store.get_research_plan(run["project_id"], run["plan_id"], run["plan_version"])
            if not plan or plan["status"] != "approved":
                raise RuntimeError("The approved research protocol is missing or no longer approved")
            result = run_literature_review(
                run["query"], run["provider"], page=1, per_page=20,
            )
            save_checkpoint(workflow_id, "literature_discovery", "result", result)
        except Exception as exc:  # Worker records failures; the API process remains healthy.
            message = f"{type(exc).__name__}: {exc}"
            terminal = run["attempt"] >= run["max_attempts"]
            updated = update_run(
                workflow_id,
                status="failed" if terminal else "queued",
                last_error=message,
                clear_lease=True,
                retry_delay_seconds=None if terminal else min(60, 2 ** run["attempt"]),
                finished=terminal,
                expected_status="running",
                lease_owner=worker_id,
            )
            if updated:
                add_event(workflow_id, "workflow_failed" if terminal else "workflow_retry_scheduled",
                          run["current_stage"], {"error": message, "attempt": run["attempt"], "max_attempts": run["max_attempts"]})
            logger.exception("Research workflow %s failed", workflow_id)
            return True

    updated = update_run(
        workflow_id,
        status="awaiting_approval",
        stage="literature_review_approval",
        progress=70,
        result=result,
        clear_lease=True,
        expected_status="running",
        lease_owner=worker_id,
    )
    if not updated:
        return True
    add_event(
        workflow_id,
        "approval_required",
        "literature_review_approval",
        {"checkpoint_stage": "literature_discovery", "candidate_count": len(result.get("candidates", [])),
         "notice": "Literature candidates are unreviewed; approve this discovery milestone before downstream synthesis."},
    )
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="ResearchOS durable workflow worker")
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    store.init_db()
    worker_id = f"{socket.gethostname()}-{os.getpid()}-{uuid4().hex[:8]}"
    logging.basicConfig(level=logging.INFO)
    logger.info("ResearchOS worker %s started", worker_id)
    while True:
        processed = process_one(worker_id)
        if args.once:
            break
        if not processed:
            time.sleep(max(args.poll_seconds, 0.5))


if __name__ == "__main__":
    main()
