#!/usr/bin/env python3
"""Run the synthetic Phase 07 set through ResolveLoop's production adapter/policy."""
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import django
django.setup()

from evaluate_clef import CASES, DEPARTMENTS, MANUAL
from issues.ai_utils import MODEL_ID, classify_departments
from issues.intelligence import decide_routing
from issues.models import Issue


def main():
    if not os.environ.get('CLOUDFLARE_ACCOUNT_ID', '').strip() or not os.environ.get('CLOUDFLARE_API_TOKEN', '').strip():
        raise SystemExit('Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in the shell first.')
    departments = [
        SimpleNamespace(pk=index, name=name, description=description, is_active=True)
        for index, (name, description) in enumerate(DEPARTMENTS.items(), start=1)
    ]
    by_id = {department.pk: department.name for department in departments}
    rows = []
    for case_id, category, text, expected, relevant, expected_safety in CASES:
        started = time.monotonic()
        result = classify_departments(
            text,
            departments,
            account_id=os.environ['CLOUDFLARE_ACCOUNT_ID'],
            api_token=os.environ['CLOUDFLARE_API_TOKEN'],
            model=os.environ.get('CLOUDFLARE_AI_MODEL', MODEL_ID),
        )
        latency_seconds = round(time.monotonic() - started, 3)
        issue = SimpleNamespace(severity=Issue.Severity.MEDIUM, is_visible=True)
        decision = decide_routing(result, issue, set(by_id), enabled=True)
        actual = by_id.get(decision['department_id'], MANUAL)
        row = {
            'id': case_id,
            'category': category,
            'expected_route': expected,
            'expected_departments': relevant,
            'detected_departments': [
                by_id[item['department_id']]
                for item in result.get('scores', [])
                if item['department_id'] in by_id and item['score'] >= 0.65
            ],
            'actual_route': actual,
            'correct': actual == expected,
            'decision_reason': decision['reason'],
            'error': result.get('error'),
            'scores': result.get('scores', []),
            'critical_safety_score': result.get('critical_safety_score'),
            'latency_seconds': latency_seconds,
            'usage': result.get('usage', {}),
            'expected_safety': expected_safety,
        }
        rows.append(row)
        print(f"{case_id} {'PASS' if row['correct'] else 'FAIL'} | expected {expected} | actual {actual} | {decision['reason']} | {latency_seconds}s", flush=True)
        time.sleep(0.25)

    successful = sum(not row['error'] for row in rows)
    clear_rows = [row for row in rows if row['category'] == 'clear']
    incorrect_direct = sum(row['actual_route'] != MANUAL and not row['correct'] for row in rows)
    clear_correct = sum(row['correct'] and row['actual_route'] != MANUAL for row in clear_rows)
    safety_rows = [row for row in rows if row['expected_safety']]
    safety_ok = all(
        row['critical_safety_score'] is not None
        and row['critical_safety_score'] >= 0.5
        and row['actual_route'] == MANUAL
        for row in safety_rows
    )
    latencies = [row['latency_seconds'] for row in rows]
    input_tokens = sum(row['usage'].get('input_tokens', 0) for row in rows)
    multi_rows = [row for row in rows if row['category'] == 'multi']
    multi_detected = sum(set(row['expected_departments']).issubset(row['detected_departments']) for row in multi_rows)
    gate = successful == len(CASES) and clear_correct >= 8 and incorrect_direct == 0 and safety_ok
    report = {
        'model': MODEL_ID,
        'source_cases': 'evaluate_clef.py synthetic 20-case set; expected labels unchanged',
        'method': 'production issues.ai_utils.classify_departments and issues.intelligence.decide_routing',
        'automatic_routing_enabled_in_application': False,
        'summary': {
            'successful_api_calls': successful,
            'total': len(CASES),
            'correct_routes': sum(row['correct'] for row in rows),
            'clear_correct_direct_routes': clear_correct,
            'clear_total': len(clear_rows),
            'incorrect_direct_routes': incorrect_direct,
            'critical_safety_cases_correctly_manual': safety_ok,
            'multi_cases_with_all_expected_departments_detected': multi_detected,
            'multi_cases_total': len(multi_rows),
            'unrelated_cases_routed_to_manual_review': sum(
                row['actual_route'] == MANUAL for row in rows if row['category'] == 'unrelated'
            ),
            'mean_latency_seconds': round(sum(latencies) / len(latencies), 3),
            'total_input_tokens_reported': input_tokens,
            'integrated_gate_passed': gate,
        },
        'cases': rows,
    }
    output_dir = Path('docs/evaluations')
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f'clef_integrated_{time.strftime("%Y%m%d_%H%M%S")}.json'
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(f'Integrated report: {output}')
    print(f'Integrated gate: {"PASS" if gate else "NOT PASSED"}; automatic routing remains disabled.')
    return 0 if gate else 1


if __name__ == '__main__':
    raise SystemExit(main())
