"""Maintain the GitHub issue history for functional QA regressions."""
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import re
from urllib.parse import quote

from check import api, load, pages, version

REPORT_NAME = re.compile(r'qa-(foundry-(\d+\.\d+)-dnd5e-(\d+\.\d+\.\d+))-auto-([0-9a-f]{20})')
EVENT_MARKER = re.compile(r'<!-- foundry-qa-(recovery|recurrence):([0-9a-f]{20}) -->')
REPORT_LINKS = {
    'regression': 'Aviso de regresión en GitHub',
    'recovery': 'Issue de regresión recuperada',
    'recurrence': 'Aviso de regresión recurrente en GitHub',
}


@dataclass
class Notice:
    issue: dict
    events: list[tuple[str, str]]


def functional_cases(evidence):
    if evidence['status'] != 'complete':
        return []
    return [
        case for section in ('runtime', 'patrol')
        for case in evidence.get(section, {}).get('results', [])
        if case['id'] not in {'environment', 'cleanup'}
    ]


def failed_cases(evidence):
    return {case['id'] for case in functional_cases(evidence) if case['status'] == 'fail'}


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


def verifies_successor(previous, candidate):
    if candidate['status'] != 'complete' or not all(
        run.get('request') and run.get('date') for run in (previous, candidate)
    ):
        return False
    if not all(candidate.get('assets', {}).get(row['id'], {}).get('loaded')
               for row in candidate['request']['modules']):
        return False
    return (datetime.fromisoformat(candidate['date']) > datetime.fromisoformat(previous['date'])
            and later_combination(previous['request'], candidate['request']))


def verifies_recovery(failed, candidate, failures):
    cases = functional_cases(candidate)
    approved = {case['id'] for case in cases if case['status'] == 'pass'}
    incomplete = {case['id'] for case in cases if case['status'] != 'pass'}
    return bool(failures) and failures <= (approved - incomplete) and verifies_successor(failed, candidate)


def link_notice(report, issue, label):
    link = f'[{label} #{issue["number"]}]({issue["html_url"]})'
    contents = report.read_text(encoding='utf-8')
    if link not in contents.splitlines():
        report.write_text(f'{contents.rstrip()}\n\n{link}\n', encoding='utf-8')


def episode_failures(notice, reports):
    events = notice.events
    if events[-1][0] == 'recovery':
        events = events[:-1]
    failures = set()
    for kind, identity in reversed(events):
        if kind == 'recovery':
            break
        if identity not in reports:
            return set()
        failures.update(failed_cases(reports[identity][1]))
    return failures


def related_notice(notices, reports, evidence, failures):
    related = []
    for notice in notices:
        kind, identity = notice.events[-1]
        state = notice.issue['state']
        if kind == 'recurrence' and state != 'open':
            continue
        if kind == 'recovery' and state == 'closed' and notice.issue.get('state_reason') not in {None, 'completed'}:
            continue
        if kind not in {'recovery', 'recurrence'} or identity not in reports:
            continue
        previous = reports[identity][1]
        if failures & episode_failures(notice, reports) and verifies_successor(previous, evidence):
            rank = (state == 'open', datetime.fromisoformat(previous['date']), -notice.issue['number'])
            related.append((rank, notice))
    return max(related, key=lambda match: match[0], default=(None, None))[1]


def record_event(notice, issue_path, report, kind, identity, section, **changes):
    body = f'{notice.issue["body"].rstrip()}\n\n<!-- foundry-qa-{kind}:{identity} -->\n{section}'
    notice.issue = api(f'{issue_path}/{notice.issue["number"]}', method='PATCH',
                       payload={'body': body, **changes})
    notice.events.append((kind, identity))
    link_notice(report, notice.issue, REPORT_LINKS[kind])


def close_recovered(notice, issue_path, base, reports, identity, report, evidence):
    kind, latest = notice.events[-1]
    if notice.issue['state'] != 'open' or kind == 'recovery' or latest not in reports:
        return
    if verifies_recovery(reports[latest][1], evidence, episode_failures(notice, reports)):
        section = (
            '### Recuperación verificada en QA\n\n'
            'Los casos que motivaron el aviso pasaron con una combinación posterior de versiones.\n\n'
            f'[Informe de recuperación]({base}/reports/{report.name})'
        )
        record_event(notice, issue_path, report, 'recovery', identity, section,
                     state='closed', state_reason='completed')
        print(f'Aviso cerrado tras verificar la recuperación en {notice.issue["html_url"]}')


def notify(reports, repository, branch, *, test=False):
    issue_path = f'repos/{repository}/issues'
    base = f'https://github.com/{repository}/blob/{quote(branch)}'
    prefix = f'<!-- foundry-qa-regression:{quote(branch, safe="")}:'
    original_marker = re.compile(re.escape(prefix) + r'([0-9a-f]{20}) -->')
    runs = []
    for path in sorted(reports.glob('qa-foundry-*-dnd5e-*-auto-*.json')):
        match = REPORT_NAME.fullmatch(path.stem)
        report = path.with_suffix('.md')
        if match and report.is_file():
            runs.append((match.groups(), report, load(path)))
    if not any(failed_cases(evidence) for _, _, evidence in runs):
        return 0
    by_identity = {parts[3]: (report, evidence) for parts, report, evidence in runs}
    notices = []
    tracked = set()
    for issue in pages(f'{issue_path}?state=all'):
        body = issue.get('body') or ''
        original = original_marker.search(body)
        if 'pull_request' in issue or not original:
            continue
        events = [('regression', original[1]), *EVENT_MARKER.findall(body)]
        notices.append(Notice(issue, events))
        for kind, identity in events:
            if identity in by_identity:
                link_notice(by_identity[identity][0], issue, REPORT_LINKS[kind])
            if kind != 'recovery':
                tracked.add(identity)

    created = 0
    runs.sort(key=lambda row: row[2].get('date', ''))
    for (static, foundry, system, identity), report, evidence in runs:
        failures = failed_cases(evidence)
        if failures and identity not in tracked:
            cases = '\n'.join(f'- `{case}`' for case in sorted(failures))
            related = related_notice(notices, by_identity, evidence, failures)
            if related is None:
                title = f'Regresión funcional en Foundry {foundry} y D&D5e {system} ({identity})'
                context = 'Simulación de QA en una rama de prueba.\n\n' if test else ''
                if test:
                    title = f'[Prueba] {title}'
                body = (
                    f'{prefix}{identity} -->\n{context}'
                    f'Fallaron estos casos del ciclo funcional de QA.\n\n{cases}\n\n'
                    f'[Informe de QA]({base}/reports/{report.name}) · '
                    f'[Auditoría estática]({base}/reports/{static}.md)'
                )
                issue = api(issue_path, payload={'title': title, 'body': body})
                notices.append(Notice(issue, [('regression', identity)]))
                link_notice(report, issue, REPORT_LINKS['regression'])
                created += 1
                print(f'Aviso creado en {issue["html_url"]}')
            else:
                section = (
                    f'### Regresión recurrente en QA\n\n{cases}\n\n'
                    f'[Nuevo informe de QA]({base}/reports/{report.name})'
                )
                changes = {'state': 'open'} if related.issue['state'] == 'closed' else {}
                record_event(related, issue_path, report, 'recurrence', identity, section, **changes)
                action = 'reabierto' if changes else 'actualizado'
                print(f'Aviso {action} por reincidencia en {related.issue["html_url"]}')
            tracked.add(identity)
        for notice in notices:
            close_recovered(notice, issue_path, base, by_identity, identity, report, evidence)
    return created


if __name__ == '__main__':
    branch = os.environ['GITHUB_REF_NAME']
    created = notify(Path('reports'), os.environ['GITHUB_REPOSITORY'], branch,
                     test=branch != os.environ['GH_DEFAULT_BRANCH'])
    print(f'Avisos de regresión creados en esta ejecución: {created}')
