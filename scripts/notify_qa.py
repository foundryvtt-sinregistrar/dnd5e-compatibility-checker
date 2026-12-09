"""Publish a single GitHub issue for each completed QA run with a functional failure."""
import os
from pathlib import Path
import re
from urllib.parse import quote

from check import api, load, pages

REPORT_NAME = re.compile(r'qa-(foundry-(\d+\.\d+)-dnd5e-(\d+\.\d+\.\d+))-auto-([0-9a-f]{20})')


def functional_failures(evidence):
    if evidence['status'] != 'complete':
        return []
    return sorted({
        case['id'] for section in ('runtime', 'patrol')
        for case in evidence.get(section, {}).get('results', [])
        if case['status'] == 'fail' and case['id'] not in {'environment', 'cleanup'}
    })


def notify(reports, repository, branch, *, test=False):
    issue_path = f'repos/{repository}/issues'
    base = f'https://github.com/{repository}/blob/{quote(branch)}'
    issues = None
    created = 0
    for path in sorted(reports.glob('qa-foundry-*-dnd5e-*-auto-*.json')):
        match = REPORT_NAME.fullmatch(path.stem)
        report = path.with_suffix('.md')
        if not match or not report.is_file():
            continue
        failures = functional_failures(load(path))
        if not failures:
            continue
        static, foundry, system, identity = match.groups()
        marker = f'<!-- foundry-qa-regression:{quote(branch, safe="")}:{identity} -->'
        if issues is None:
            issues = [issue for issue in pages(f'{issue_path}?state=all') if 'pull_request' not in issue]
        issue = next((entry for entry in issues if marker in (entry.get('body') or '')), None)
        if issue is None:
            title = f'Regresión funcional en Foundry {foundry} y D&D5e {system} ({identity})'
            context = 'Simulación de QA en una rama de prueba.\n\n' if test else ''
            if test:
                title = f'[Prueba] {title}'
            cases = '\n'.join(f'- `{case}`' for case in failures)
            body = (
                f'{marker}\n{context}'
                f'Fallaron estos casos del ciclo funcional de QA.\n\n{cases}\n\n'
                f'[Informe de QA]({base}/reports/{report.name}) · '
                f'[Auditoría estática]({base}/reports/{static}.md)'
            )
            issue = api(issue_path, payload={'title': title, 'body': body})
            issues.append(issue)
            created += 1
            print(f'Aviso creado en {issue["html_url"]}')
        else:
            print(f'Aviso existente en {issue["html_url"]}')
        link = f'[Aviso de regresión en GitHub #{issue["number"]}]({issue["html_url"]})'
        contents = report.read_text(encoding='utf-8')
        if link not in contents.splitlines():
            report.write_text(f'{contents.rstrip()}\n\n{link}\n', encoding='utf-8')
    return created


if __name__ == '__main__':
    branch = os.environ['GITHUB_REF_NAME']
    created = notify(Path('reports'), os.environ['GITHUB_REPOSITORY'], branch,
                     test=branch != os.environ['GH_DEFAULT_BRANCH'])
    print(f'Avisos de regresión creados en esta ejecución: {created}')
