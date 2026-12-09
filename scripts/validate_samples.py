#!/usr/bin/env python3
"""Structural validation only; a PASS is not full source coverage or model readiness."""
import csv
import hashlib
import json
from datetime import date
from pathlib import Path

def read(path):
    with path.open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    assert rows and all(all(v is not None and v != '' for v in r.values()) for r in rows)
    return rows

def dates(rows, key):
    ds = [date.fromisoformat(r[key]) for r in rows]
    assert ds == sorted(set(ds))
    return ds

def validate(root):
    files = ['us_policy_target_changes.csv', 'kr_policy_decisions_sample.csv', 'kr_grdp_sample.csv', 'kr_policy_rate_history.csv']
    us, kr, grdp, history = [read(root / name) for name in files]
    dates(us, 'effective_date')
    assert len(us) == 61
    assert all(0 <= float(r['lower_pct']) <= float(r['upper_pct']) <= 20 and
               float(r['upper_pct']) - float(r['lower_pct']) in (0, .25) for r in us)
    assert all((a['lower_pct'], a['upper_pct']) != (b['lower_pct'], b['upper_pct']) for a,b in zip(us,us[1:]))
    dates(kr, 'decision_date')
    assert len(kr) == 3
    assert all(float(r['new_pct']) - float(r['previous_pct']) == .25 for r in kr)
    assert all(float(a['new_pct']) == float(b['previous_pct']) for a,b in zip(kr,kr[1:]))
    assert len(grdp) == len({(r['period'],r['region']) for r in grdp}) == 5
    assert all(r['period'] == '2026-Q2' and r['status'] == 'PROVISIONAL_EXPERIMENTAL'
               and date.fromisoformat(r['release_date']) == date(2026,9,29)
               and -100 <= float(r['real_grdp_yoy_pct']) <= 100 for r in grdp)
    dates(history, 'date')
    assert len(history) == 63
    assert sum(r['event_type']=='RATE_CHANGE' for r in history) == 61
    assert all(0 <= float(r['policy_rate_pct']) <= 20 for r in history)
    assert all(a['policy_rate_pct'] != b['policy_rate_pct'] or b['event_type']=='REGIME_CHANGE'
               for a,b in zip(history,history[1:]))
    assert [r['regime'] for r in history if r['event_type']=='REGIME_CHANGE']==['BASE_RATE']
    assert not any(r['date']=='2018-04-20' for r in history)
    assert all(next(h['policy_rate_pct'] for h in history if h['date']==r['decision_date'])==r['new_pct'] for r in kr)
    return {name: {'rows': len(rows), 'sha256': hashlib.sha256((root/name).read_bytes()).hexdigest(),
                   'structural_checks': 'PASS', 'coverage': 'partial / not model-ready'}
            for name,rows in zip(files,[us,kr,grdp,history])}

if __name__ == '__main__':
    print(json.dumps(validate(Path('data/processed')), indent=2, ensure_ascii=False))
