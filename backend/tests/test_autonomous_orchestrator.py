import pytest

from app.autonomous_orchestrator import (
    AutonomousOrchestrator,
    AutonomousRun,
    PRIORITY_ORDER,
    RunState,
    STAGE_CONTRACTS,
)


def _artifacts(priority):
    return {name: f"sha256:{priority.value}:{name}" for name in STAGE_CONTRACTS[priority].required_artifacts}


def test_autonomous_run_advances_all_p0_to_p8_without_intermediate_approval():
    engine = AutonomousOrchestrator()
    run = engine.start(AutonomousRun("run-1"))
    assert run.state is RunState.RUNNING
    for priority in PRIORITY_ORDER:
        run = engine.complete_stage(run, priority, _artifacts(priority))
    assert run.state is RunState.AWAITING_FINAL_APPROVAL
    assert run.current_priority is PRIORITY_ORDER[-1]
    assert all(run.stages[item.value].status == "completed" for item in PRIORITY_ORDER)
    assert run.final_approval_by is None


def test_stage_cannot_complete_without_required_artifacts():
    engine = AutonomousOrchestrator()
    run = engine.start(AutonomousRun("run-2"))
    with pytest.raises(ValueError, match="missing required artifacts"):
        engine.complete_stage(run, PRIORITY_ORDER[0], {})


def test_stages_must_complete_in_order():
    engine = AutonomousOrchestrator()
    run = engine.start(AutonomousRun("run-3"))
    with pytest.raises(ValueError, match="P0–P8 order"):
        engine.complete_stage(run, PRIORITY_ORDER[1], _artifacts(PRIORITY_ORDER[1]))


def test_blocked_run_requires_explicit_resume():
    engine = AutonomousOrchestrator()
    run = engine.start(AutonomousRun("run-4"))
    engine.block(run, "Dataset license needs authorization")
    assert run.state is RunState.BLOCKED
    with pytest.raises(ValueError, match="Only blocked"):
        engine.complete_stage(run, PRIORITY_ORDER[0], _artifacts(PRIORITY_ORDER[0]))
    engine.resume(run)
    assert run.state is RunState.RUNNING
    assert not run.blockers


def test_only_final_submission_requires_researcher_approval():
    engine = AutonomousOrchestrator()
    run = engine.start(AutonomousRun("run-5"))
    with pytest.raises(ValueError, match="after all P0–P8"):
        engine.approve_final_submission(run, "researcher-1")
    for priority in PRIORITY_ORDER:
        engine.complete_stage(run, priority, _artifacts(priority))
    engine.approve_final_submission(run, "researcher-1")
    assert run.state is RunState.APPROVED_FOR_SUBMISSION
    assert run.final_approval_by == "researcher-1"


def test_researcher_identity_cannot_be_blank():
    engine = AutonomousOrchestrator()
    run = engine.start(AutonomousRun("run-6"))
    for priority in PRIORITY_ORDER:
        engine.complete_stage(run, priority, _artifacts(priority))
    with pytest.raises(ValueError, match="identity is required"):
        engine.approve_final_submission(run, " ")
