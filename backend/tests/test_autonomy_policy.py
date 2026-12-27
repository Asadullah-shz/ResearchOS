import pytest

from app.autonomy_policy import (
    ActionClass,
    AutonomyLimits,
    AutonomyPolicy,
    Authorization,
)


def test_reversible_research_runs_without_intermediate_approval():
    decision = AutonomyPolicy().authorize(ActionClass.REVERSIBLE_RESEARCH)
    assert decision.authorization is Authorization.ALLOW


def test_bounded_experiments_are_autonomous():
    decision = AutonomyPolicy().authorize(ActionClass.RESOURCE_BOUNDED_EXECUTION)
    assert decision.authorization is Authorization.ALLOW


def test_external_or_regulated_work_requires_its_own_authorization():
    policy = AutonomyPolicy()
    blocked = policy.authorize(ActionClass.EXTERNAL_OR_REGULATED)
    allowed = policy.authorize(
        ActionClass.EXTERNAL_OR_REGULATED,
        external_authorization_present=True,
    )
    assert blocked.authorization is Authorization.REQUIRE_EXTERNAL_AUTHORIZATION
    assert allowed.authorization is Authorization.ALLOW


def test_final_submission_is_the_only_normal_researcher_approval_gate():
    policy = AutonomyPolicy()
    blocked = policy.authorize(ActionClass.FINAL_EXTERNAL_SUBMISSION)
    approved = policy.authorize(
        ActionClass.FINAL_EXTERNAL_SUBMISSION,
        final_researcher_approval_present=True,
    )
    assert blocked.authorization is Authorization.REQUIRE_FINAL_RESEARCHER_APPROVAL
    assert approved.authorization is Authorization.ALLOW


def test_integrity_blockers_and_budget_overruns_fail_closed():
    policy = AutonomyPolicy()
    integrity = policy.authorize(
        ActionClass.REVERSIBLE_RESEARCH,
        integrity_blocker="unverifiable primary data",
    )
    budget = policy.authorize(
        ActionClass.RESOURCE_BOUNDED_EXECUTION,
        within_budget=False,
    )
    assert integrity.authorization is Authorization.DENY
    assert budget.authorization is Authorization.DENY


def test_autonomy_limits_must_be_positive():
    with pytest.raises(ValueError, match="greater than zero"):
        AutonomyLimits(max_iterations=0)
