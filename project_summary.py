"""Whole-project declared workload; independent of personnel capacity screening."""
from engine import convert


def project_summary(state, project):
    entries = [e for e in state['entries'] if e['project_id'] == project['id']]
    included = [e for e in entries if e.get('status') not in ('withdrawn', 'returned')
                and e.get('duplicate') != 'duplicate']
    values = {e['id']: convert(e.get('amount'), e.get('unit'), state['config']) for e in included}
    missing = [eid for eid, value in values.items() if value is None]
    groups={}
    for entry in included:
        groups.setdefault((entry['person_id'],entry.get('start'),entry.get('end')),[]).append(entry)
    uncertain = [e['id'] for rows in groups.values() if len(rows)>1
                 for e in rows if e.get('duplicate') == 'pending']
    known = sum(value for value in values.values() if value is not None)
    total = None if missing else known
    expected = convert(project.get('expected_amount'), project.get('expected_unit') or '工日', state['config'])
    delta = known - expected if expected is not None else None
    if expected is None:
        status = '未设预计工时'
    elif delta > 1e-9:
        status = '已知申报已超预计' if missing or uncertain else '超出预计工时'
    elif missing or uncertain:
        status = '资料待补 / 待核'
    else:
        status = '未超预计工时'
    people = []
    for person in state['people']:
        rows = [e for e in entries if e['person_id'] == person['id']]
        if not rows:
            continue
        ids = [e['id'] for e in rows if e['id'] in values]
        unknown = [eid for eid in ids if values[eid] is None]
        subtotal = sum(values[eid] for eid in ids if values[eid] is not None)
        people.append(dict(person_id=person['id'], entry_ids=[e['id'] for e in rows],
                           included_ids=ids, missing_ids=unknown, known_workdays=subtotal,
                           total_workdays=None if unknown else subtotal))
    return dict(project_id=project['id'], included_ids=list(values), missing_ids=missing,
                uncertain_ids=uncertain, excluded_ids=[e['id'] for e in entries if e['id'] not in values],
                known_workdays=known, total_workdays=total, expected_workdays=expected,
                difference_workdays=(total - expected) if total is not None and expected is not None else None,
                known_difference_workdays=delta,
                usage_ratio=total / expected if total is not None and expected is not None and expected > 0 else None,
                status=status, people=people)


def project_summaries(state):
    return [project_summary(state, project) for project in state['projects']]
