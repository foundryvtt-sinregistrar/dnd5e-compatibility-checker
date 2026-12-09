"""Publish regression notices and close them when a later QA run verifies recovery."""
from datetime import datetime
import os
from pathlib import Path
import re
from urllib.parse import quote

from check import api, load, pages, version

REPORT_NAME = re.compile(r'qa-(foundry-(\d+\.\d+)-dnd5e-(\d+\.\d+\.\d+))-auto-([0-9a-f]{20})')
RECOVERY_MARKER = re.compile(r'<!-- foundry-qa-recovery:([0-9a-f]{20}) -->')


def functional_cases(evidence):
    if evidence['status'] != 'complete':
        return []
    return [
        case for section in ('runtime', 'patrol')
        for case in evidence.get(section, {}).get('results', [])
        if case['id'] not in {'environment', 'cleanup'}
    ]


def version_rank(value):
    base, separator, suffix = value.split('+', 1)[0].partition('-')
    if separator and not re.fullmatch(r'[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*', suffix):
        raise ValueError(f'Unsupported version: {value}')
    prerelease = tuple((not part.isdigit(), int(part) if part.isdigit() else part)
                      for part in suffix.split('.')) if separator else ()
    return version(base), not separator, prerelease


def components(request):
    system = request['system']
    return {
        ('foundry',): (request['foundry'], None),
        ('system', system['repo']): (system['tag'].removeprefix('release-'), system['sha']),
        **{('module', row['repo'], row['id']): (row['version'], row['sha']) for row in request['modules']},
    }


def later_combination(failed, candidate):
    earlier = components(failed)
    later = components(candidate)
    advances = False
    for package, previous in earlier.items():
        if package not in later:
            return False
        current = later[package]
        if current == previous:
            continue
        try:
            before, after = version_rank(previous[0]), version_rank(current[0])
        except ValueError:
            return False
        if after <= before:
            return False
        advances = True
    return advances


def verifies_recovery(failed, candidate, failures):
    if not candidate.get('request') or not candidate.get('date'):
        return False
    cases = functional_cases(candidate)
    approved = {case['id'] for case in cases if case['status'] == 'pass'}
    incomplete = {case['id'] for case in cases if case['status'] != 'pass'}
    if not failures <= (approved - incomplete):
        return False
    if not all(candidate.get('assets', {}).get(row['id'], {}).get('loaded')
               for row in candidate['request']['modules']):
        return False
    return (datetime.fromisoformat(candidate['date']) > datetime.fromisoformat(failed['date'])
            and later_combination(failed['request'], candidate['request']))


def link_notice(report, issue, label):
    link = f'[{label} #{issue["number"]}]({issue["html_url"]})'
    contents = report.read_text(encoding='utf-8')
    if link not in contents.splitlines():
        report.write_text(f'{contents.rstrip()}\n\n{link}\n', encoding='utf-8')


def record_recovery(issue, path, base, reports, failed, failures):
    saved = RECOVERY_MARKER.search(issue.get('body') or '')
    if saved:
        if saved[1] in reports:
            link_notice(reports[saved[1]][0], issue, 'Issue de regresión recuperada')
        return
    if issue.get('state') != 'open' or not failed.get('request') or not failed.get('date'):
        return
    for identity, (summary, recovery) in sorted(reports.items(), key=lambda row: row[1][1].get('date', '')):
        if not verifies_recovery(failed, recovery, failures):
            continue
        body = (
            f'{issue["body"].rstrip()}\n\n'
            f'<!-- foundry-qa-recovery:{identity} -->\n'
            '### Recuperación verificada en QA\n\n'
            'Los casos que motivaron el aviso pasaron con una combinación posterior de versiones.\n\n'
            f'[Informe de recuperación]({base}/reports/{summary.name})'
        )
        api(f'{path}/{issue["number"]}', method='PATCH',
            payload={'body': body, 'state': 'closed', 'state_reason': 'completed'})
        link_notice(summary, issue, 'Issue de regresión recuperada')
        print(f'Aviso cerrado tras verificar la recuperación en {issue["html_url"]}')
        return


def notify(reports, repository, branch, *, test=False):
    issue_path = f'repos/{repository}/issues'
    base = f'https://github.com/{repository}/blob/{quote(branch)}'
    issues = None
    created = 0
    runs = []
    for path in sorted(reports.glob('qa-foundry-*-dnd5e-*-auto-*.json')):
        match = REPORT_NAME.fullmatch(path.stem)
        report = path.with_suffix('.md')
        if match and report.is_file():
            runs.append((match.groups(), report, load(path)))
    by_identity = {parts[3]: (report, evidence) for parts, report, evidence in runs}
    for (static, foundry, system, identity), report, evidence in runs:
        failures = {case['id'] for case in functional_cases(evidence) if case['status'] == 'fail'}
        if not failures:
            continue
        marker = f'<!-- foundry-qa-regression:{quote(branch, safe="")}:{identity} -->'
        if issues is None:
            issues = [issue for issue in pages(f'{issue_path}?state=all') if 'pull_request' not in issue]
        issue = next((entry for entry in issues if marker in (entry.get('body') or '')), None)
        if issue is None:
            title = f'Regresión funcional en Foundry {foundry} y D&D5e {system} ({identity})'
            context = 'Simulación de QA en una rama de prueba.\n\n' if test else ''
            if test:
                title = f'[Prueba] {title}'
            cases = '\n'.join(f'- `{case}`' for case in sorted(failures))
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
        link_notice(report, issue, 'Aviso de regresión en GitHub')
        record_recovery(issue, issue_path, base, by_identity, evidence, failures)
    return created


if __name__ == '__main__':
    branch = os.environ['GITHUB_REF_NAME']
    created = notify(Path('reports'), os.environ['GITHUB_REPOSITORY'], branch,
                     test=branch != os.environ['GH_DEFAULT_BRANCH'])
    print(f'Avisos de regresión creados en esta ejecución: {created}')
