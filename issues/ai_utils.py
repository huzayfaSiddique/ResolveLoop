"""Cloudflare Workers AI adapter for independent department questions."""
import json
import math
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MODEL_ID = '@cf/cloudflare/clef-flash'
API_MODEL_NAME = 'clef-flash'
REQUEST_TIMEOUT_SECONDS = 10
MAX_CLASSIFICATION_CHARACTERS = 2000
MAX_LABEL_CHARACTERS = 300
MAX_DEPARTMENT_QUESTIONS = 62  # Clef accepts up to 64 questions; two are reserved.
NONE_LABEL = 'none/unclear — no listed department matches this issue'
NONE_QUESTION = 'none_unclear'
SAFETY_QUESTION = 'critical_safety'
SAFE_ERROR_CODES = {
    'missing_credentials', 'authentication_failed', 'rate_limited',
    'provider_unavailable', 'request_timeout', 'connection_failed',
    'invalid_provider_response', 'empty_issue_text', 'input_too_long',
    'invalid_department', 'duplicate_department_label', 'no_active_departments',
    'too_many_departments', 'private_report', 'critical_report', 'ai_disabled',
}


def _failure(error_code):
    return {'model': MODEL_ID, 'scores': [], 'error': error_code}


def _candidate_questions(active_departments):
    questions = {}
    department_by_key = {}
    labels_seen = set()
    ids_seen = set()
    for department in active_departments:
        if not getattr(department, 'is_active', True):
            continue
        department_id = getattr(department, 'pk', None)
        name = getattr(department, 'name', '')
        description = getattr(department, 'description', '')
        if (not isinstance(department_id, int) or isinstance(department_id, bool)
                or not isinstance(name, str) or not name.strip()
                or not isinstance(description, str)):
            return None, None, 'invalid_department'
        label = f'{name.strip()} — {description.strip()}' if description.strip() else name.strip()
        if len(label) > MAX_LABEL_CHARACTERS:
            return None, None, 'invalid_department'
        if label.casefold() in labels_seen or department_id in ids_seen:
            return None, None, 'duplicate_department_label'
        key = f'department_{department_id}'
        responsibilities = description.strip() or 'the responsibilities described by its name'
        questions[key] = {
            'type': 'noul',
            'instructions': (
                f'Does this complaint explicitly describe a problem requiring the {name.strip()} '
                f'department to perform work? Responsibilities: {responsibilities} Assess '
                'independently of other departments and identify separate problems that may '
                'require this department. Do not assume unspecified faults.'
            ),
        }
        labels_seen.add(label.casefold())
        ids_seen.add(department_id)
        department_by_key[key] = {'department_id': department_id, 'label': label}
    if not questions:
        return None, None, 'no_active_departments'
    if len(questions) > MAX_DEPARTMENT_QUESTIONS:
        return None, None, 'too_many_departments'
    questions[NONE_QUESTION] = {
        'type': 'noul',
        'instructions': (
            'Is the complaint unrelated to all listed department responsibilities, or too vague '
            'to identify any department reliably?'
        ),
    }
    questions[SAFETY_QUESTION] = {
        'type': 'noul',
        'instructions': (
            'Does this complaint indicate an immediate physical safety hazard, such as active '
            'electrical sparks, fire, smoke, exposed live wires, or imminent injury?'
        ),
    }
    return questions, department_by_key, None


def _request_cloudflare(payload, *, account_id, api_token, model=MODEL_ID):
    """Make one bounded hosted inference request; never return provider text to users."""
    url = f'https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}'
    body = json.dumps(payload).encode('utf-8')
    request = Request(
        url,
        data=body,
        headers={'Authorization': f'Bearer {api_token}', 'Content-Type': 'application/json'},
        method='POST',
    )
    with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode('utf-8'))


def _provider_failure(error):
    if isinstance(error, HTTPError):
        if error.code in {401, 403}:
            return 'authentication_failed'
        if error.code == 429:
            return 'rate_limited'
        if error.code >= 500:
            return 'provider_unavailable'
        return 'invalid_provider_response'
    if isinstance(error, TimeoutError):
        return 'request_timeout'
    if isinstance(error, (URLError, ConnectionError, OSError)):
        reason = getattr(error, 'reason', None)
        if isinstance(reason, TimeoutError):
            return 'request_timeout'
        return 'connection_failed'
    if isinstance(error, (json.JSONDecodeError, UnicodeDecodeError, HTTPException, TypeError, KeyError, AttributeError)):
        return 'invalid_provider_response'
    return None


def _validated_answers(raw_result, questions, department_by_key):
    if not isinstance(raw_result, dict) or raw_result.get('success') is not True:
        return None
    errors = raw_result.get('errors', [])
    if not isinstance(errors, list) or errors:
        return None
    result = raw_result.get('result')
    if not isinstance(result, dict) or result.get('model') != API_MODEL_NAME:
        return None
    answers = result.get('answers')
    if not isinstance(answers, dict) or set(answers) != set(questions):
        return None

    checked = {}
    for key in questions:
        answer = answers.get(key)
        if not isinstance(answer, dict) or answer.get('type') != 'noul':
            return None
        score = answer.get('noul')
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            return None
        try:
            score = float(score)
        except (OverflowError, ValueError):
            return None
        if not math.isfinite(score) or not 0 <= score <= 1:
            return None
        checked[key] = score

    scores = [
        {**department_by_key[key], 'score': checked[key]}
        for key in department_by_key
    ]
    scores.append({'department_id': None, 'label': NONE_LABEL, 'score': checked[NONE_QUESTION]})
    scores.sort(key=lambda item: (-item['score'], item['label']))
    output = {
        'model': MODEL_ID,
        'scores': scores,
        'critical_safety_score': checked[SAFETY_QUESTION],
    }
    usage = result.get('usage')
    if isinstance(usage, dict):
        safe_usage = {
            key: value for key, value in usage.items()
            if key in {'input_tokens', 'output_tokens'}
            and isinstance(value, int) and not isinstance(value, bool) and value >= 0
        }
        if safe_usage:
            output['usage'] = safe_usage
    return output


def classify_departments(text, active_departments, *, account_id=None, api_token=None, model=MODEL_ID):
    """Return validated department scores or a sanitized failure category.

    The caller supplies only title and description. Questions are rebuilt from
    current active department records on every call so admin edits take effect.
    """
    if not isinstance(text, str) or not text.strip():
        return _failure('empty_issue_text')
    if len(text) > MAX_CLASSIFICATION_CHARACTERS:
        return _failure('input_too_long')
    questions, department_by_key, error = _candidate_questions(active_departments)
    if error:
        return _failure(error)
    if not isinstance(account_id, str) or not account_id.strip() or not isinstance(api_token, str) or not api_token.strip():
        return _failure('missing_credentials')
    if model != MODEL_ID:
        return _failure('invalid_provider_response')
    payload = {'model': API_MODEL_NAME, 'state': text, 'questions': questions}
    try:
        raw_result = _request_cloudflare(
            payload, account_id=account_id.strip(), api_token=api_token.strip(), model=model,
        )
    except Exception as error:
        error_code = _provider_failure(error)
        if error_code:
            return _failure(error_code)
        raise
    result = _validated_answers(raw_result, questions, department_by_key)
    return result if result is not None else _failure('invalid_provider_response')
