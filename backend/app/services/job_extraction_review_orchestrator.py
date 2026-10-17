import re
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from app.core.errors import ApplicationError
from app.schemas.review import ReviewIssue, ReviewResult
from app.services.job_extraction_review_decision_service import (
    ReviewedJobExtraction,
    apply_job_extraction_review,
    is_complete_job_extraction_correction,
)
from app.services.job_extraction_review_service import review_job_extraction
from app.services.review_service import ReviewService


@dataclass(frozen=True)
class JobExtractionCandidate:
    metadata: dict[str, str | None]
    activities: list[dict[str, Any]]
    requirements: list[dict[str, Any]]


@dataclass(frozen=True)
class JobExtractionReviewOutcome:
    extraction: ReviewedJobExtraction
    review_results: tuple[ReviewResult, ...]


RetryExtractor = Callable[[list[str]], Awaitable[JobExtractionCandidate]]


async def review_job_extraction_with_retry(
    *,
    content: str,
    candidate: JobExtractionCandidate,
    review_service: ReviewService | None = None,
    retry_extractor: RetryExtractor | None = None,
    max_retries: int = 1,
) -> JobExtractionReviewOutcome:
    if max_retries not in {0, 1}:
        raise ValueError("max_retries must be 0 or 1.")
    initial_review = _guard_contract_term_correction(
        _normalize_review_decision(
        await _review_candidate(
            content=content,
            candidate=candidate,
            review_service=review_service,
        ),
        candidate,
        ),
        candidate,
        content,
    )
    if initial_review.decision != "retry":
        return JobExtractionReviewOutcome(
            extraction=_apply(candidate, initial_review),
            review_results=(initial_review,),
        )
    if max_retries == 0 or retry_extractor is None:
        manual_review = _manual_review_result(
            initial_review,
            "Für die Extraktion ist kein weiterer Retry verfügbar.",
        )
        return JobExtractionReviewOutcome(
            extraction=_apply(candidate, manual_review),
            review_results=(initial_review, manual_review),
        )
    try:
        retried_candidate = await retry_extractor(initial_review.retry_instructions)
    except ApplicationError as exception:
        manual_review = _manual_review_result(initial_review, exception.message)
        return JobExtractionReviewOutcome(
            extraction=_apply(candidate, manual_review),
            review_results=(initial_review, manual_review),
        )
    if _is_less_complete(retried_candidate, candidate):
        manual_review = _manual_review_result(
            initial_review,
            "Der Extraktions-Retry lieferte weniger quellenbasierte Tätigkeiten oder "
            "Anforderungen als der ursprüngliche Kandidat.",
        )
        return JobExtractionReviewOutcome(
            extraction=_apply(candidate, manual_review),
            review_results=(initial_review, manual_review),
        )
    retried_review = _guard_contract_term_correction(
        _normalize_review_decision(
        await _review_candidate(
            content=content,
            candidate=retried_candidate,
            review_service=review_service,
            attempt=2,
            retry_instructions=initial_review.retry_instructions,
        ),
        retried_candidate,
        ),
        retried_candidate,
        content,
    )
    if retried_review.decision == "retry":
        retried_review = _manual_review_result(
            retried_review,
            "Die maximale Anzahl von einem Extraktions-Retry wurde erreicht.",
        )
    return JobExtractionReviewOutcome(
        extraction=_apply(retried_candidate, retried_review),
        review_results=(initial_review, retried_review),
    )


async def _review_candidate(
    *,
    content: str,
    candidate: JobExtractionCandidate,
    review_service: ReviewService | None,
    attempt: int = 1,
    retry_instructions: list[str] | None = None,
) -> ReviewResult:
    return await review_job_extraction(
        content=content,
        metadata=candidate.metadata,
        activities=candidate.activities,
        requirements=candidate.requirements,
        review_service=review_service,
        attempt=attempt,
        retry_instructions=retry_instructions,
    )


def _apply(candidate: JobExtractionCandidate, review_result: ReviewResult) -> ReviewedJobExtraction:
    return apply_job_extraction_review(
        metadata=candidate.metadata,
        activities=candidate.activities,
        requirements=candidate.requirements,
        review_result=review_result,
    )


def _manual_review_result(review_result: ReviewResult, technical_error: str) -> ReviewResult:
    return review_result.model_copy(
        update={
            "status": "manual_review_required",
            "decision": "manual_review",
            "technical_error": technical_error,
        }
    )


def _normalize_review_decision(
    review_result: ReviewResult, candidate: JobExtractionCandidate
) -> ReviewResult:
    """Make the review decision consistent with its executable result."""
    review_result = _promote_accept_with_correction(review_result, candidate)
    return _retry_if_correction_is_not_applicable(review_result)


def _guard_contract_term_correction(
    review_result: ReviewResult,
    candidate: JobExtractionCandidate,
    source_text: str,
) -> ReviewResult:
    """Reject reviewer-added contract terms that cannot be found in the source."""
    if review_result.decision != "correct":
        return review_result
    corrected_metadata = review_result.corrected_result.get("metadata")
    if not isinstance(corrected_metadata, dict):
        return review_result
    original = candidate.metadata.get("contract_term")
    corrected = corrected_metadata.get("contract_term")
    if not isinstance(corrected, str) or not corrected.strip() or corrected == original:
        return review_result
    if _source_contains_exact_value(source_text, corrected):
        return review_result

    issues = list(review_result.issues)
    issues.append(
        ReviewIssue(
            field="metadata.contract_term",
            issue_type="hallucination",
            severity="critical",
            message=(
                "The reviewer-added contract term is not present in the supplied "
                "source text and was therefore rejected."
            ),
            evidence=corrected,
        )
    )
    return review_result.model_copy(
        update={
            "status": "manual_review_required",
            "decision": "manual_review",
            "issues": issues,
            "technical_error": (
                "Die Reviewer-Korrektur der Befristung ist nicht wortgleich im "
                "Quelltext belegt."
            ),
        }
    )


def _source_contains_exact_value(source_text: str, value: str) -> bool:
    """Compare text robustly while allowing only formatting-level differences."""
    def normalize(text: str) -> str:
        text = unicodedata.normalize("NFKC", text).casefold()
        text = re.sub(r"[‐‑‒–—−]", "-", text)
        return re.sub(r"\s+", " ", text).strip()

    return normalize(value) in normalize(source_text)


def _promote_accept_with_correction(
    review_result: ReviewResult, candidate: JobExtractionCandidate
) -> ReviewResult:
    """Apply a complete correction even if the reviewer labels it ``accept``.

    Some review models return a corrected extraction while selecting ``accept``.
    The decision has precedence in the normal path, so without this guard a
    source-backed correction such as a company name is silently discarded.
    """
    corrected = review_result.corrected_result
    candidate_result = {
        "metadata": candidate.metadata,
        "activities": candidate.activities,
        "requirements": candidate.requirements,
    }
    if (
        review_result.decision != "accept"
        or not is_complete_job_extraction_correction(corrected)
        or corrected == candidate_result
    ):
        return review_result
    issues = list(review_result.issues)
    issues.append(
        ReviewIssue(
            field="review_decision",
            issue_type="schema_error",
            severity="medium",
            message=(
                "The reviewer returned a changed corrected_result with decision=accept; "
                "the backend applied it as a correction."
            ),
        )
    )
    return review_result.model_copy(
        update={"status": "corrected", "decision": "correct", "issues": issues}
    )


def _retry_if_correction_is_not_applicable(review_result: ReviewResult) -> ReviewResult:
    """Convert an unusable correction into an actionable extraction retry."""
    if (
        review_result.decision != "correct"
        or is_complete_job_extraction_correction(review_result.corrected_result)
    ):
        return review_result
    instructions = list(review_result.retry_instructions)
    instructions.append(
        "Re-extract metadata, activities, and requirements completely. The prior "
        "review correction could not be applied; fix every documented issue."
    )
    instructions.extend(
        issue.message for issue in review_result.issues if issue.message not in instructions
    )
    return review_result.model_copy(
        update={
            "status": "retry_requested",
            "decision": "retry",
            "retry_instructions": instructions,
            "technical_error": "The reviewer correction was incomplete or invalid.",
        }
    )


def _is_less_complete(
    candidate: JobExtractionCandidate,
    baseline: JobExtractionCandidate,
) -> bool:
    """A review retry may refine items but must never silently shrink the extraction."""
    return (
        len(candidate.activities) < len(baseline.activities)
        or len(candidate.requirements) < len(baseline.requirements)
    )
