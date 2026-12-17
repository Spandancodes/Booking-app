"""Compare multisets so one new test cannot conceal a missing older one."""
from collections import Counter
import json
from pathlib import Path
from xml.etree import ElementTree

here = Path(__file__).resolve().parent
evidence = here.parent / '.artifacts' / 'phase-3' / 'acceptance'
baseline = json.loads((here / 'phase2e-inventory.json').read_text())


def cases(name):
    nodes = ElementTree.parse(evidence / (name + '.xml')).findall('.//testcase')
    if not nodes or any(child.tag in {'failure', 'error', 'skipped'} for n in nodes for child in n):
        raise SystemExit('Incomplete or failing suite ' + name)
    return Counter(n.get('classname') + '::' + n.get('name') for n in nodes)


backend = Counter()
report = {}
for suite, names in baseline.items():
    old, current = Counter(names), cases(suite)
    if old - current:
        raise SystemExit(f'{suite} missing {(old-current).total()} cases')
    if suite.startswith('backend-'):
        backend.update(current)
    elif current != cases(suite + '-first'):
        raise SystemExit('Repeat inventory changed for ' + suite)
    report[suite] = dict(previous=old.total(), added=(current-old).total(), passed=current.total())
if backend != cases('backend-regression'):
    raise SystemExit('Backend category union differs from the repeat run')
print(json.dumps(report, indent=2))
(evidence / 'phase3-comparison.json').write_text(json.dumps(report, indent=2))
