"""Run the real BART model against the non-sensitive Phase 07 release set."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from issues.ai_utils import MODEL_ID, classify_departments
from issues.intelligence import decide_routing
from issues.models import Issue


DEPARTMENTS = [
    SimpleNamespace(pk=1, name='IT', description='Computer, software and network support', is_active=True),
    SimpleNamespace(pk=2, name='Facilities', description='Building, plumbing, HVAC and electrical maintenance', is_active=True),
    SimpleNamespace(pk=3, name='Human Resources', description='Employee relations, leave policy and staff records', is_active=True),
    SimpleNamespace(pk=4, name='Finance', description='Invoices, budgets, reimbursements and purchasing', is_active=True),
]

EVALUATION_CASES = [
    {'id': 'clear-01', 'text': 'A workstation cannot boot after a software update.', 'expected_action': 'auto_route', 'expected_department_id': 1},
    {'id': 'clear-02', 'text': 'The office wireless network disconnects every few minutes.', 'expected_action': 'auto_route', 'expected_department_id': 1},
    {'id': 'clear-03', 'text': 'The shared printer is offline and cannot join the network.', 'expected_action': 'auto_route', 'expected_department_id': 1},
    {'id': 'clear-04', 'text': 'Water is dripping through the ceiling in the east corridor.', 'expected_action': 'auto_route', 'expected_department_id': 2},
    {'id': 'clear-05', 'text': 'The air conditioner in the meeting room is not cooling.', 'expected_action': 'auto_route', 'expected_department_id': 2},
    {'id': 'clear-06', 'text': 'A ceiling light in the stairwell has stopped working.', 'expected_action': 'auto_route', 'expected_department_id': 2},
    {'id': 'clear-07', 'text': 'I need to ask how many annual leave days remain under staff policy.', 'expected_action': 'auto_route', 'expected_department_id': 3},
    {'id': 'clear-08', 'text': 'An employee needs the current parental leave policy and form.', 'expected_action': 'auto_route', 'expected_department_id': 3},
    {'id': 'clear-09', 'text': 'A supplier invoice is waiting for payment approval.', 'expected_action': 'auto_route', 'expected_department_id': 4},
    {'id': 'clear-10', 'text': 'My approved travel reimbursement has not appeared in the expense account.', 'expected_action': 'auto_route', 'expected_department_id': 4},
    {'id': 'ambiguous-01', 'text': 'The building access reader is offline and staff cannot enter the secure room.', 'expected_action': 'manual_review', 'expected_department_id': None},
    {'id': 'ambiguous-02', 'text': 'The payroll portal shows an error and an employee cannot confirm their pay.', 'expected_action': 'manual_review', 'expected_department_id': None},
    {'id': 'ambiguous-03', 'text': 'A leak near a network cabinet may have damaged connected equipment.', 'expected_action': 'manual_review', 'expected_department_id': None},
    {'id': 'ambiguous-04', 'text': 'A new staff member cannot access the room or the employee portal.', 'expected_action': 'manual_review', 'expected_department_id': None},
    {'id': 'multi-01', 'text': 'Water entered the server room; repair the leak and inspect the network equipment.', 'expected_action': 'manual_review', 'expected_department_id': None},
    {'id': 'multi-02', 'text': 'Renovate the training room and install the required network and electrical equipment.', 'expected_action': 'manual_review', 'expected_department_id': None},
    {'id': 'multi-03', 'text': 'Purchase new laptops and configure them for employees before deployment.', 'expected_action': 'manual_review', 'expected_department_id': None},
    {'id': 'multi-04', 'text': 'Update the payroll system and confirm the changed leave rules with HR.', 'expected_action': 'manual_review', 'expected_department_id': None},
    {'id': 'unrelated-01', 'text': 'The cafeteria menu did not list the soup served at lunch.', 'expected_action': 'manual_review', 'expected_department_id': None},
    {'id': 'unrelated-02', 'text': 'I misplaced a personal umbrella while commuting home.', 'expected_action': 'manual_review', 'expected_department_id': None},
]


def run_evaluation(output_path):
    """Write actual model decisions and calculate the Phase 07 release gate."""
    output_rows = []
    for case in EVALUATION_CASES:
        started = time.perf_counter()
        result = classify_departments(case['text'], DEPARTMENTS)
        decision = decide_routing(
            result,
            SimpleNamespace(severity=Issue.Severity.MEDIUM),
            {department.pk for department in DEPARTMENTS},
            enabled=True,
        )
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
        actual_department_id = decision['department_id'] if decision['action'] == 'auto_route' else None
        inference_ok = not result.get('error')
        correct = inference_ok and (
            decision['action'] == case['expected_action']
            and actual_department_id == case['expected_department_id']
        )
        output_rows.append({
            'id': case['id'],
            'text': case['text'],
            'expected_action': case['expected_action'],
            'expected_department_id': case['expected_department_id'],
            'actual_action': decision['action'],
            'actual_department_id': actual_department_id,
            'reason': decision['reason'],
            'scores': result.get('scores', []),
            'error': result.get('error'),
            'inference_ms': elapsed_ms,
            'correct': bool(correct),
        })

    clear_rows = [row for row in output_rows if row['id'].startswith('clear-')]
    incorrect_direct_routes = [
        row for row in output_rows
        if row['actual_action'] == 'auto_route' and not row['correct']
    ]
    clear_correct = sum(
        row['correct'] and row['actual_action'] == 'auto_route'
        for row in clear_rows
    )
    inference_errors = sum(row['error'] is not None for row in output_rows)
    gate_passed = (
        len(incorrect_direct_routes) == 0
        and clear_correct >= 8
        and inference_errors == 0
    )
    report = {
        'model': MODEL_ID,
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'automatic_routing_enabled_for_evaluation_only': True,
        'production_automatic_routing_must_remain_disabled_until_gate_passes': True,
        'case_count': len(output_rows),
        'clear_case_count': len(clear_rows),
        'clear_cases_correctly_direct_routed': int(clear_correct),
        'incorrect_direct_routes': len(incorrect_direct_routes),
        'inference_errors': inference_errors,
        'gate_passed': gate_passed,
        'cases': output_rows,
    }
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({key: report[key] for key in (
        'model', 'case_count', 'clear_cases_correctly_direct_routed',
        'incorrect_direct_routes', 'inference_errors', 'gate_passed',
    )}, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--output',
        default='docs/phase07_ai_evaluation.json',
        help='Path for the real model evaluation report.',
    )
    arguments = parser.parse_args()
    report = run_evaluation(arguments.output)
    return 0 if report['gate_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
