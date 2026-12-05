"""Check build pins and installed Python packages against OSV; record an inventory."""
import argparse
from datetime import datetime, timezone
from importlib import metadata
import json
from pathlib import Path
import re
import urllib.request


def inventory(requirements: Path) -> list[dict]:
    packages = {(d.metadata['Name'].lower(), d.version) for d in metadata.distributions()}
    for line in requirements.read_text().splitlines():
        match = re.match(r'^([\w.-]+)==([^;\s]+)', line)
        if match:
            packages.add((match[1].lower(), match[2]))
    return [{'package': {'name': name, 'ecosystem': 'PyPI'}, 'version': version}
            for name, version in sorted(packages)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='build/dependency-audit.json')
    args = parser.parse_args()
    queries = inventory(Path(__file__).resolve().parents[1] / 'packaging/requirements-build.txt')
    request = urllib.request.Request('https://api.osv.dev/v1/querybatch',
        data=json.dumps({'queries': queries}).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=45) as response:
        result = json.load(response)
    results = result.get('results', [])
    if len(results) != len(queries) or any(r.get('next_page_token') for r in results):
        raise SystemExit('Advisory check returned an incomplete response.')
    findings = [{**query, 'advisories': row.get('vulns', [])} for query, row in zip(queries, results)]
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({'checked_at': datetime.now(timezone.utc).isoformat(),
        'source': 'https://osv.dev', 'packages': findings}, indent=2) + '\n')
    affected = [f for f in findings if f['advisories']]
    for finding in affected:
        print(f"{finding['package']['name']} {finding['version']}: " + ', '.join(v['id'] for v in finding['advisories']))
    print(f'Checked {len(findings)} package/version pairs; {len(affected)} with advisories. Inventory: {output}')
    return bool(affected)


if __name__ == '__main__':
    raise SystemExit(main())
