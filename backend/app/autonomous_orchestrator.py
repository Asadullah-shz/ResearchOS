"""Stage-aware orchestration contract for autonomous research runs.

This module is deliberately provider- and persistence-agnostic. The worker and
API layer own persistence, tool execution, isolation, and project authorization.
A stage cannot be marked complete without its required artifact manifest.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class ResearchPriority(StrEnum):
    P0_ORCHESTRATION = "p0_orchestration"
    P1_LITERATURE = "p1_literature"
    P2_DATA = "p2_data"
    P3_METHODOLOGY = "p3_methodology"
    P4_EXPERIMENTS = "p4_experiments"
    P5_VALIDATION = "p5_validation"
    P6_SCIENTIFIC_REVIEW = "p6_scientific_review"
    P7_PUBLICATION = "p7_publication"
    P8_OPERATIONS = "p8_operations"


PRIORITY_ORDER = tuple(ResearchPriority)


class RunState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    BLOCKED = "blocked"
    AWAITING_FINAL_APPROVAL = "awaiting_final_approval"
    APPROVED_FOR_SUBMISSION = "approved_for_submission"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass(frozen=True)
class StageContract:
    priority: ResearchPriority
    required_artifacts: tuple[str, ...]
    description: str


STAGE_CONTRACTS = {
    ResearchPriority.P0_ORCHESTRATION: StageContract(
        ResearchPriority.P0_ORCHESTRATION,
        ("research_question", "execution_plan", "budget"),
        "Durable, resumable execution plan and bounded run budget.",
    ),
    ResearchPriority.P1_LITERATURE: StageContract(
        ResearchPriority.P1_LITERATURE,
        ("source_register", "novelty_assessment", "evidence_map"),
        "Traceable literature corpus, novelty assessment, and evidence map.",
    ),
    ResearchPriority.P2_DATA: StageContract(
        ResearchPriority.P2_DATA,
        ("dataset_manifest", "license_assessment", "data_quality_report"),
        "Versioned dataset provenance, permitted-use assessment, and quality report.",
    ),
    ResearchPriority.P3_METHODOLOGY: StageContract(
        ResearchPriority.P3_METHODOLOGY,
        ("protocol", "hypotheses", "analysis_plan"),
        "Defensible methodology, hypotheses, and pre-specified analysis plan.",
    ),
    ResearchPriority.P4_EXPERIMENTS: StageContract(
        ResearchPriority.P4_EXPERIMENTS,
        ("experiment_code", "execution_manifest", "raw_results"),
        "Reproducible, isolated, resource-bounded experimental execution.",
    ),
    ResearchPriority.P5_VALIDATION: StageContract(
        ResearchPriority.P5_VALIDATION,
        ("statistical_report", "robustness_report", "reproducibility_report"),
        "Statistical, robustness, uncertainty, and reproducibility validation.",
    ),
    ResearchPriority.P6_SCIENTIFIC_REVIEW: StageContract(
        ResearchPriority.P6_SCIENTIFIC_REVIEW,
        ("claim_evidence_graph", "independent_review", "limitations_register"),
        "Independent challenge of claims, evidence, limitations, and contradictions.",
    ),
    ResearchPriority.P7_PUBLICATION: StageContract(
        ResearchPriority.P7_PUBLICATION,
        ("manuscript", "venue_compliance_report", "submission_package"),
        "Complete manuscript and venue-specific submission package.",
    ),
    ResearchPriority.P8_OPERATIONS: StageContract(
        ResearchPriority.P8_OPERATIONS,
        ("security_report", "audit_log", "recovery_manifest"),
        "Operational security, auditability, recovery, and runtime reliability.",
    ),
}


@dataclass
class StageRecord:
    priority: ResearchPriority
    status: str = "pending"
    artifacts: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass
class AutonomousRun:
    run_id: str
    state: RunState = RunState.QUEUED
    current_priority: ResearchPriority = ResearchPriority.P0_ORCHESTRATION
    stages: dict[str, StageRecord] = field(default_factory=lambda: {
        stage.value: StageRecord(stage) for stage in PRIORITY_ORDER
    })
    blockers: list[str] = field(default_factory=list)
    final_approval_by: str | None = None


class AutonomousOrchestrator:
    """Fail-closed stage coordinator; no intermediate researcher approval."""

    def start(self, run: AutonomousRun) -> AutonomousRun:
        if run.state is not RunState.QUEUED:
            raise ValueError("Only queued runs can start")
        run.state = RunState.RUNNING
        run.stages[run.current_priority.value].status = "running"
        return run

    def complete_stage(
        self,
        run: AutonomousRun,
        priority: ResearchPriority,
        artifacts: dict[str, str],
        warnings: list[str] | None = None,
    ) -> AutonomousRun:
        if run.state is not RunState.RUNNING:
            raise ValueError("Run must be active to complete a stage")
        if priority is not run.current_priority:
            raise ValueError("Stages must complete in declared P0–P8 order")
        contract = STAGE_CONTRACTS[priority]
        missing = [name for name in contract.required_artifacts if not artifacts.get(name)]
        if missing:
            raise ValueError(f"{priority.value} missing required artifacts: {', '.join(missing)}")
        record = run.stages[priority.value]
        record.status = "completed"
        record.artifacts = dict(artifacts)
        record.warnings = list(warnings or [])
        index = PRIORITY_ORDER.index(priority)
        if index == len(PRIORITY_ORDER) - 1:
            run.state = RunState.AWAITING_FINAL_APPROVAL
        else:
            run.current_priority = PRIORITY_ORDER[index + 1]
            run.stages[run.current_priority.value].status = "running"
        return run

    def block(self, run: AutonomousRun, reason: str) -> AutonomousRun:
        if not reason.strip():
            raise ValueError("A blocker reason is required")
        run.blockers.append(reason.strip())
        run.state = RunState.BLOCKED
        run.stages[run.current_priority.value].status = "blocked"
        return run

    def resume(self, run: AutonomousRun) -> AutonomousRun:
        if run.state is not RunState.BLOCKED:
            raise ValueError("Only blocked runs can be resumed")
        run.blockers.clear()
        run.state = RunState.RUNNING
        run.stages[run.current_priority.value].status = "running"
        return run

    def approve_final_submission(self, run: AutonomousRun, researcher_id: str) -> AutonomousRun:
        if run.state is not RunState.AWAITING_FINAL_APPROVAL:
            raise ValueError("Final approval is available only after all P0–P8 stages complete")
        if not researcher_id.strip():
            raise ValueError("Researcher identity is required")
        run.final_approval_by = researcher_id
        run.state = RunState.APPROVED_FOR_SUBMISSION
        return run
