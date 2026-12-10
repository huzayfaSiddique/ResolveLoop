"""Lazy adapter for the approved local zero-shot department classifier."""
from functools import lru_cache
import math

MODEL_ID = 'facebook/bart-large-mnli'
MAX_CLASSIFICATION_CHARACTERS = 2000
MAX_LABEL_CHARACTERS = 300
NONE_LABEL = 'none/unclear — no listed department matches this issue'
SAFE_ERROR_CODES = {
    'ai_dependencies_missing',
    'model_unavailable',
    'invalid_model_response',
    'empty_issue_text',
    'input_too_long',
    'invalid_department',
    'duplicate_department_label',
    'no_active_departments',
}


def _failure(error_code):
    return {'model': MODEL_ID, 'scores': [], 'error': error_code}


def _candidate_labels(active_departments):
    candidates = []
    labels_seen = set()
    department_ids = set()
    for department in active_departments:
        if not getattr(department, 'is_active', True):
            continue
        department_id = getattr(department, 'pk', None)
        name = getattr(department, 'name', '')
        description = getattr(department, 'description', '')
        if not isinstance(department_id, int) or isinstance(department_id, bool):
            return None, 'invalid_department'
        if not isinstance(name, str) or not name.strip() or not isinstance(description, str):
            return None, 'invalid_department'
        label = f'{name.strip()} — {description.strip()}' if description.strip() else name.strip()
        if len(label) > MAX_LABEL_CHARACTERS:
            return None, 'invalid_department'
        normalized_label = label.casefold()
        if normalized_label in labels_seen or department_id in department_ids:
            return None, 'duplicate_department_label'
        labels_seen.add(normalized_label)
        department_ids.add(department_id)
        candidates.append({'department_id': department_id, 'label': label})
    if not candidates:
        return None, 'no_active_departments'
    if NONE_LABEL.casefold() in labels_seen:
        return None, 'duplicate_department_label'
    candidates.append({'department_id': None, 'label': NONE_LABEL})
    return candidates, None


@lru_cache(maxsize=1)
def _load_classifier():
    """Load the optional model only when an enabled request needs it."""
    from transformers import pipeline

    return pipeline(
        'zero-shot-classification',
        model=MODEL_ID,
        device=-1,
    )


def _controlled_model_failure(error):
    """Translate expected dependency/model-service failures without hiding code bugs."""
    module = type(error).__module__
    if isinstance(error, ImportError):
        return 'ai_dependencies_missing'
    if isinstance(error, (OSError, RuntimeError, TimeoutError, ConnectionError)):
        return 'model_unavailable'
    if module.startswith(('transformers', 'huggingface_hub', 'requests', 'urllib3')):
        return 'model_unavailable'
    if isinstance(error, ValueError):
        return 'invalid_model_response'
    return None


def classify_departments(text, active_departments, *, classifier=None):
    """Return validated independent model scores, or a safe failure category.

    Only the title/description text supplied by the caller and department labels
    reach the local classifier. Overlong issue text falls back instead of being
    truncated into a potentially overconfident direct route.
    """
    if not isinstance(text, str) or not text.strip():
        return _failure('empty_issue_text')
    if len(text) > MAX_CLASSIFICATION_CHARACTERS:
        return _failure('input_too_long')
    candidates, error = _candidate_labels(active_departments)
    if error:
        return _failure(error)

    labels = [candidate['label'] for candidate in candidates]
    try:
        selected_classifier = classifier if classifier is not None else _load_classifier()
        raw_result = selected_classifier(text, labels, multi_label=True)
    except Exception as error:
        error_code = _controlled_model_failure(error)
        if error_code:
            return _failure(error_code)
        raise

    if isinstance(raw_result, list) and len(raw_result) == 1:
        raw_result = raw_result[0]
    if not isinstance(raw_result, dict):
        return _failure('invalid_model_response')
    output_labels = raw_result.get('labels')
    output_scores = raw_result.get('scores')
    if not isinstance(output_labels, list) or not isinstance(output_scores, list):
        return _failure('invalid_model_response')
    if len(output_labels) != len(candidates) or len(output_scores) != len(candidates):
        return _failure('invalid_model_response')

    candidate_by_label = {candidate['label']: candidate for candidate in candidates}
    seen_labels = set()
    scores = []
    for label, score in zip(output_labels, output_scores):
        if not isinstance(label, str) or label not in candidate_by_label or label in seen_labels:
            return _failure('invalid_model_response')
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            return _failure('invalid_model_response')
        numeric_score = float(score)
        if not math.isfinite(numeric_score) or not 0 <= numeric_score <= 1:
            return _failure('invalid_model_response')
        seen_labels.add(label)
        scores.append({
            'department_id': candidate_by_label[label]['department_id'],
            'label': label,
            'score': numeric_score,
        })
    if seen_labels != set(candidate_by_label):
        return _failure('invalid_model_response')
    scores.sort(key=lambda item: (-item['score'], item['label']))
    return {'model': MODEL_ID, 'scores': scores}
