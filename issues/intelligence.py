"""Pure, deterministic policy for choosing AI direct routing or manual review."""
import math

from .ai_utils import MODEL_ID
from .models import Issue

TOP_SCORE_THRESHOLD = 0.85
RUNNER_UP_THRESHOLD = 0.65
MINIMUM_SCORE_GAP = 0.20
CRITICAL_SAFETY_THRESHOLD = 0.50

REASON_MESSAGES = {
    'automatic_routing_disabled': 'Automatic routing is disabled; review the suggestions and route manually.',
    'critical_safety_review': 'Critical reports require immediate human review.',
    'private_report_review': 'Private reports are not sent to the external classifier; review and route manually.',
    'classifier_failed': 'The classifier could not provide a valid result; route this report manually.',
    'unclear_candidate': 'No department is a clear match; route this report manually.',
    'score_below_threshold': 'The top model score is below the direct-routing threshold.',
    'possible_multiple_departments': 'More than one candidate scored strongly; decide the required work orders manually.',
    'ambiguous_scores': 'The leading scores are too close for direct routing.',
    'department_unavailable': 'The leading department is inactive or has no active manager.',
    'clear_department_match': 'One eligible department passed the conservative routing thresholds.',
    'issue_no_longer_pending': 'Another authorized action changed this report while classification was running.',
}


def _manual(reason):
    return {
        'action': 'manual_review',
        'reason': reason,
        'message': REASON_MESSAGES[reason],
        'department_id': None,
    }


def validate_classifier_scores(result):
    if not isinstance(result, dict) or result.get('model') != MODEL_ID:
        return None
    if result.get('error'):
        return None
    scores = result.get('scores')
    if not isinstance(scores, list) or len(scores) < 2:
        return None
    seen_labels = set()
    seen_department_ids = set()
    saw_unclear = False
    checked = []
    for item in scores:
        if not isinstance(item, dict):
            return None
        label = item.get('label')
        department_id = item.get('department_id')
        score = item.get('score')
        if not isinstance(label, str) or not label.strip() or label in seen_labels:
            return None
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            return None
        try:
            score = float(score)
        except (OverflowError, ValueError):
            return None
        if not math.isfinite(score) or not 0 <= score <= 1:
            return None
        if department_id is None:
            if saw_unclear or 'none/unclear' not in label.casefold():
                return None
            saw_unclear = True
        elif isinstance(department_id, bool) or not isinstance(department_id, int) or department_id in seen_department_ids:
            return None
        else:
            seen_department_ids.add(department_id)
        seen_labels.add(label)
        checked.append({**item, 'score': score})
    if not saw_unclear:
        return None
    return sorted(checked, key=lambda item: (-item['score'], item['label']))


def decide_routing(result, issue, eligible_department_ids, *, enabled):
    """Apply fixed thresholds to validated independent scores; never mutate data."""
    severity = getattr(issue, 'severity', issue)
    if severity == Issue.Severity.CRITICAL:
        return _manual('critical_safety_review')
    if not getattr(issue, 'is_visible', True):
        return _manual('private_report_review')
    scores = validate_classifier_scores(result)
    if scores is None:
        return _manual('classifier_failed')
    if not enabled:
        return _manual('automatic_routing_disabled')
    safety_score = result.get('critical_safety_score')
    if isinstance(safety_score, bool) or not isinstance(safety_score, (int, float)):
        return _manual('classifier_failed')
    try:
        safety_score = float(safety_score)
    except (OverflowError, ValueError):
        return _manual('classifier_failed')
    if not math.isfinite(safety_score) or not 0 <= safety_score <= 1:
        return _manual('classifier_failed')
    if safety_score >= CRITICAL_SAFETY_THRESHOLD:
        return _manual('critical_safety_review')

    departments = [item for item in scores if item['department_id'] is not None]
    unclear = next(item for item in scores if item['department_id'] is None)
    if not departments:
        return _manual('unclear_candidate')
    ranked_departments = sorted(departments, key=lambda item: (-item['score'], item['label']))
    top = ranked_departments[0]
    runner_up_score = ranked_departments[1]['score'] if len(ranked_departments) > 1 else 0
    if unclear['score'] >= top['score']:
        return _manual('unclear_candidate')
    if top['score'] < TOP_SCORE_THRESHOLD:
        return _manual('score_below_threshold')
    if sum(item['score'] >= RUNNER_UP_THRESHOLD for item in departments) >= 2:
        return _manual('possible_multiple_departments')
    if top['score'] - runner_up_score < MINIMUM_SCORE_GAP:
        return _manual('ambiguous_scores')

    eligible_ids = set(eligible_department_ids)
    if top['department_id'] not in eligible_ids:
        return _manual('department_unavailable')
    return {
        'action': 'auto_route',
        'reason': 'clear_department_match',
        'message': REASON_MESSAGES['clear_department_match'],
        'department_id': top['department_id'],
    }
