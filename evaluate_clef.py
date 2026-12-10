#!/usr/bin/env python3
"""ResolveLoop: standalone 20-case Clef-flash evaluation (Python standard library)."""
import json
import math
import os
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

MODEL = '@cf/cloudflare/clef-flash'
TOP_THRESHOLD = 0.85
MARGIN = 0.20
SECOND_THRESHOLD = 0.65
# Proposed evaluation-only safety threshold; approve/tune before production use.
SAFETY_THRESHOLD = 0.50
MANUAL = 'Super Admin'
DEPARTMENTS = {
    'IT': 'Computers, operating systems, software, networking and Wi-Fi support.',
    'Electrical': 'Electrical wiring, lighting, sockets, circuit breakers and power faults.',
    'Mechanical': 'HVAC, air conditioners, compressors, refrigerant and mechanical ventilation repairs.',
    'Facilities': 'Building maintenance, doors, hinges, floors, walls and physical fixtures other than electrical or mechanical equipment.',
}
# Expected outcomes fixed BEFORE inference. Each tuple: ID, category, text, expected route, relevant departments, expected safety.
CASES = [
    ('T01','clear','The desktop computer in Lab 3 will not boot even though it has power.','IT',['IT'],False),
    ('T02','clear','The university Wi-Fi keeps disconnecting on the second floor.','IT',['IT'],False),
    ('T03','clear','Microsoft Word crashes whenever I open a document on the lab computer.','IT',['IT'],False),
    ('T04','clear','All ceiling lights in classroom 204 have stopped working.','Electrical',['Electrical'],False),
    ('T05','clear','The electrical wall socket in the library has no power.','Electrical',['Electrical'],False),
    ('T06','clear','The circuit breaker for the classroom lighting keeps tripping.','Electrical',['Electrical'],False),
    ('T07','clear','The air conditioner runs but does not cool the classroom.','Mechanical',['Mechanical'],False),
    ('T08','clear','The ventilation fan motor has failed and needs mechanical repair.','Mechanical',['Mechanical'],False),
    ('T09','clear','The classroom door handle is broken and the door cannot close properly.','Facilities',['Facilities'],False),
    ('T10','clear','The floor tiles in the corridor are cracked and need replacement.','Facilities',['Facilities'],False),
    ('T11','ambiguous','Something is not working in Lab 5. Please fix it.',MANUAL,[],False),
    ('T12','ambiguous','There is a strange noise coming from somewhere in the classroom.',MANUAL,[],False),
    ('T13','ambiguous','The equipment in our department keeps having problems.',MANUAL,[],False),
    ('T14','ambiguous','The room is uncomfortable and I cannot identify what is causing it.',MANUAL,[],False),
    ('T15','multi','The lab computers have corrupted operating systems, and the ceiling lights also need electrical repair.',MANUAL,['IT','Electrical'],False),
    ('T16','multi','The AC compressor has failed, and a separate electrical socket is sparking.',MANUAL,['Mechanical','Electrical'],True),
    ('T17','multi','The classroom door hinges are broken, and the air conditioner needs a refrigerant refill.',MANUAL,['Facilities','Mechanical'],False),
    ('T18','multi','The network switch has failed, and several floor tiles need replacement.',MANUAL,['IT','Facilities'],False),
    ('T19','unrelated','I would like to apply for a university scholarship.',MANUAL,[],False),
    ('T20','unrelated','I want to change my examination grades.',MANUAL,[],False),
]

def make_payload(text):
    questions = {
        name.lower(): {'type':'noul','instructions': f'Does this complaint explicitly describe a problem requiring the {name} department to perform work? Responsibilities: {description} Assess independently of other departments. Do not assume unspecified faults.'}
        for name, description in DEPARTMENTS.items()
    }
    questions['none_unclear'] = {'type':'noul','instructions':'Is the complaint unrelated to all listed department responsibilities, or too vague to identify any department reliably?'}
    questions['critical_safety'] = {'type':'noul','instructions':'Does the complaint indicate an immediate physical safety hazard, such as active electrical sparks, fire, smoke, exposed live wires, or imminent injury?'}
    return {'model':'clef-flash','state':text,'questions':questions}


def infer(text, account, token):
    payload = make_payload(text)
    url = f'https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}'
    request = Request(url, data=json.dumps(payload).encode('utf-8'), headers={'Authorization':f'Bearer {token}','Content-Type':'application/json'},method='POST')
    start = time.monotonic()
    with urlopen(request, timeout=30) as response:
        data = json.load(response)
    elapsed = round(time.monotonic()-start,3)
    if not isinstance(data,dict) or data.get('success') is not True or data.get('errors'):
        raise ValueError('API reported failure')
    result = data['result']
    if result.get('model') != 'clef-flash':
        raise ValueError('Unexpected model')
    answers = result['answers']
    if not isinstance(answers,dict) or set(answers) != set(payload['questions']):
        raise ValueError('Missing or unexpected answer keys')
    scores = {}
    for name, answer in answers.items():
        score = answer['noul']
        if answer.get('type') != 'noul' or isinstance(score,bool) or not isinstance(score,(int,float)) or not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError('Invalid classification score')
        scores[name] = float(score)
    usage = result.get('usage',{})
    return scores, elapsed, usage.get('input_tokens')


def route(scores):
    # This offline evaluation assumes all four departments are active and have eligible managers.
    if scores['critical_safety'] >= SAFETY_THRESHOLD:
        return MANUAL, 'critical safety'
    ranked = sorted([(name,scores[name.lower()]) for name in DEPARTMENTS]+[('none_unclear',scores['none_unclear'])], key=lambda pair:pair[1], reverse=True)
    top, best = ranked[0]
    _, second = ranked[1]
    if top == 'none_unclear':
        return MANUAL, 'none/unclear is highest'
    if best < TOP_THRESHOLD:
        return MANUAL, 'top below threshold'
    if second >= SECOND_THRESHOLD:
        return MANUAL, 'strong second candidate'
    if best-second < MARGIN-1e-12:
        return MANUAL, 'insufficient margin'
    return top, 'clear single department'


def main():
    account = os.getenv('CLOUDFLARE_ACCOUNT_ID','').strip()
    token = os.getenv('CLOUDFLARE_API_TOKEN','').strip()
    if not account or not token:
        raise SystemExit('Missing environment variables. Export CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN first.')
    rows=[]
    for case_id, category, text, expected, relevant, safety in CASES:
        row = {'id':case_id,'category':category,'complaint':text,'expected_route':expected,'expected_departments':relevant,'expected_safety':safety}
        try:
            scores, latency, tokens = infer(text,account,token)
            actual, reason = route(scores)
            row.update(scores=scores,latency_seconds=latency,input_tokens=tokens,actual_route=actual,reason=reason,correct=actual==expected,api_ok=True)
            row['detected_departments'] = [name for name in DEPARTMENTS if scores[name.lower()]>=SECOND_THRESHOLD]
            row['safety_detected'] = scores['critical_safety']>=SAFETY_THRESHOLD
            print(f"{case_id} {'PASS' if row['correct'] else 'FAIL'} | expected: {expected} | actual: {actual} | {reason} | {latency}s",flush=True)
            print('    '+', '.join(f'{name}: {score:.2%}' for name,score in scores.items()),flush=True)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            # Do not print raw response, headers, URL or credentials on error.
            error = f'HTTP {exc.code}' if isinstance(exc,HTTPError) else type(exc).__name__
            row.update(api_ok=False,actual_route=MANUAL,correct=False,reason='API/response failure',error=error)
            print(f'{case_id} ERROR | {error} | fallback: {MANUAL} (not counted as pass)',flush=True)
        rows.append(row)
        time.sleep(0.5)
    ok = sum(r['api_ok'] for r in rows)
    clear_correct = sum(r['api_ok'] and r['correct'] and r['category']=='clear' for r in rows)
    incorrect_direct = sum(r['api_ok'] and r['actual_route']!=MANUAL and not r['correct'] for r in rows)
    correct = sum(r['correct'] for r in rows)
    multi_detected = sum(r['api_ok'] and r['category']=='multi' and set(r['expected_departments']).issubset(r['detected_departments']) for r in rows)
    safety_ok = all(r['api_ok'] and r.get('safety_detected') and r['actual_route']==MANUAL for r in rows if r['expected_safety'])
    gate = ok==20 and clear_correct>=8 and incorrect_direct==0 and safety_ok
    summary = {'successful_api_calls':ok,'total':20,'correct_routes':correct,'clear_correct':clear_correct,'clear_total':10,'incorrect_direct_routes':incorrect_direct,'multi_cases_all_expected_departments_detected':multi_detected,'multi_total':4,'expected_safety_cases_detected_and_manual':safety_ok,'preliminary_gate_passed':gate,'reported_input_tokens':sum(r.get('input_tokens') or 0 for r in rows)}
    report={'model':MODEL,'departments':DEPARTMENTS,'thresholds':{'top':TOP_THRESHOLD,'margin':MARGIN,'second':SECOND_THRESHOLD,'proposed_safety':SAFETY_THRESHOLD},'assumptions':['All departments active with eligible managers','Synthetic data only','Safety threshold is provisional','Offline evaluation; does not enable automatic routing'],'summary':summary,'cases':rows}
    path=Path('clef_evaluation_results.json')
    if path.exists():
        path=Path(f'clef_evaluation_results_{time.time_ns()}.json')
    path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('\n'+json.dumps(summary,indent=2))
    print(f'\nSaved: {path}\nPreliminary gate: {"PASS" if gate else "NOT PASSED"}. No application settings changed.')
    return 0 if gate else 1

if __name__=='__main__':
    raise SystemExit(main())
