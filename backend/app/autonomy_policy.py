"""Policy primitives for fully autonomous ResearchOS execution.

This module defines *when* an autonomous agent may proceed. It does not grant
permissions to tools, execute code, or replace project authorization checks.
All side-effecting capabilities must still be enforced by their owning service.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ResearchStage(StrEnum):
    DISCOVERY = "discovery"
    LITERATURE = "literature"
    NOVELTY_ASSESSMENT = "novelty_assessment"
    METHODOLOGY = "methodology"
    DATA_ACQUISITION = "data_acquisition"
    DATA_VALIDATION = "data_validation"
    EXPERIMENTATION = "experimentation"
    STATISTICAL_VALIDATION = "statistical_validation"
    SYNTHESIS = "synthesis"
    SCIENTIFIC_REVIEW = "scientific_review"
    MANUSCRIPT = "manuscript"
    PUBLICATION_PREPARATION = "publication_preparation"
    FINAL_SUBMISSION = "final_submission"


class ActionClass(StrEnum):
    REVERSIBLE_RESEARCH = "reversible_research"
    RESOURCE_BOUNDED_EXECUTION = "resource_bounded_execution"
    EXTERNAL_OR_REGULATED = "external_or_regulated"
    FINAL_EXTERNAL_SUBMISSION = "final_external_submission"


class Authorization(StrEnum):
    ALLOW = "allow"
    REQUIRE_EXTERNAL_AUTHORIZATION = "require_external_authorization"
    REQUIRE_FINAL_RESEARCHER_APPROVAL = "require_final_researcher_approval"
    DENY = "deny"


@dataclass(frozen=True)
class AutonomyLimits:
    """Hard limits applied to each autonomous research run."""

    max_iterations: int = 12
    max_agent_steps: int = 160
    max_wall_time_seconds: int = 21_600
    max_llm_calls: int = 250
    max_dataset_bytes: int = 2_000_000_000
    max_experiment_seconds: int = 3_600
    max_retries_per_stage: int = 3

    def __post_init__(self) -> None:
        for name, value in self.__dict__.items():
            if value <= 0:
                raise ValueError(f"{name} must be greater than zero")


@dataclass(frozen=True)
class AutonomyDecision:
    authorization: Authorization
    reason: str
    requires_audit_event: bool = True


@dataclass(frozen=True)
class AutonomyPolicy:
    """Fully autonomous execution with final-submission-only researcher approval.

    Human approval is not requested at intermediate research milestones.
    Ethical, legal, privacy, licensing, and external-account authorizations
    remain mandatory and cannot be bypassed by enabling autonomous mode.
    """

    limits: AutonomyLimits = AutonomyLimits()
    mode: str = "fully_autonomous"

    def authorize(
        self,
        action: ActionClass,
        *,
        within_budget: bool = True,
        external_authorization_present: bool = False,
        final_researcher_approval_present: bool = False,
        integrity_blocker: str | None = None,
    ) -> AutonomyDecision:
        if integrity_blocker:
            return AutonomyDecision(
                Authorization.DENY,
                f"Research integrity blocker: {integrity_blocker}",
            )
        if not within_budget:
            return AutonomyDecision(
                Authorization.DENY,
                "The action exceeds the configured autonomous execution budget.",
            )
        if action is ActionClass.EXTERNAL_OR_REGULATED:
            if not external_authorization_present:
                return AutonomyDecision(
                    Authorization.REQUIRE_EXTERNAL_AUTHORIZATION,
                    "This activity requires separate legal, ethics, privacy, licensing, or account authorization.",
                )
            return AutonomyDecision(Authorization.ALLOW, "Required external authorization is present.")
        if action is ActionClass.FINAL_EXTERNAL_SUBMISSION:
            if not final_researcher_approval_present:
                return AutonomyDecision(
                    Authorization.REQUIRE_FINAL_RESEARCHER_APPROVAL,
                    "The complete submission package requires explicit researcher approval.",
                )
            return AutonomyDecision(Authorization.ALLOW, "Final researcher approval is present.")
        if action is ActionClass.RESOURCE_BOUNDED_EXECUTION:
            return AutonomyDecision(
                Authorization.ALLOW,
                "Execution may proceed autonomously inside the isolated, resource-bounded execution service.",
            )
        return AutonomyDecision(
            Authorization.ALLOW,
            "Reversible research work may proceed autonomously; record provenance and audit events.",
        )
