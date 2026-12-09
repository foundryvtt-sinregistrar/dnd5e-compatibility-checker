#!/usr/bin/env python3
"""Read-only static audit. Never imports or executes downloaded module code."""
import argparse, datetime, json, os, re, subprocess, tempfile, urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from qa_requests import queue

API = 'https://api.github.com/'
FOUNDRY_RELEASES = 'https://foundryvtt.com/releases/'

def api(path, *, payload=None, method=None):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'dnd5e-compatibility-checker'}
    if os.environ.get('GH_TOKEN'): headers['Authorization'] = 'Bearer ' + os.environ['GH_TOKEN']
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(payload).encode('utf-8')
    request = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)

def pages(path):
    result = []
    separator = '&' if '?' in path else '?'
    for page in range(1, 100):
        batch = api(f'{path}{separator}per_page=100&page={page}')
        result.extend(batch)
        if len(batch) < 100: return result
    raise RuntimeError('Pagination limit exceeded')

def latest_published_release(repo):
    releases = pages(f'repos/{repo}/releases')
    return max(
        (release for release in releases if not release['draft'] and release['published_at']),
        key=lambda release: (release['published_at'], release['id']),
        default=None,
    )


class FoundryReleases(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_release = False
        self.release = None
        self.stable = False
        self.releases = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set(attrs.get('class', '').split())
        if tag == 'li' and 'release' in classes:
            self.in_release = True
            self.release = None
            self.stable = False
        elif self.in_release and tag == 'a':
            match = re.fullmatch(r'/releases/(\d+\.\d+)/?', attrs.get('href', ''))
            if match:
                self.release = match[1]
        elif self.in_release and tag == 'span' and {'release-tag', 'stable'} <= classes:
            self.stable = True

    def handle_endtag(self, tag):
        if self.in_release and tag == 'li':
            if self.stable and self.release:
                self.releases.append(self.release)
            self.in_release = False


def latest_stable_foundry(html):
    parser = FoundryReleases()
    parser.feed(html)
    if not parser.releases:
        raise RuntimeError('No se pudo identificar una release estable en ' + FOUNDRY_RELEASES)
    return max(parser.releases, key=version)


def foundry_release():
    request = urllib.request.Request(FOUNDRY_RELEASES, headers={'User-Agent': 'dnd5e-compatibility-checker'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return latest_stable_foundry(response.read().decode('utf-8'))


def clone(repo, ref, destination):
    destination.mkdir(parents=True)
    git = ['git', '-C', str(destination)]
    subprocess.run([*git, 'init', '--quiet'], check=True, timeout=30)
    subprocess.run([*git, 'fetch', '--quiet', '--depth=1', f'https://github.com/{repo}.git', f'refs/tags/{ref}'],
                   check=True, timeout=300)
    subprocess.run([*git, 'checkout', '--quiet', '--detach', 'FETCH_HEAD'], check=True, timeout=60)
    return subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True, timeout=30).strip()

def load(path):
    def unique(pairs):
        out = {}
        for k, v in pairs:
            if k in out: raise ValueError(f'Duplicate key: {k}')
            out[k] = v
        return out
    return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)

def version(value):
    if not re.fullmatch(r'\d+(?:\.\d+){0,3}', str(value)): raise ValueError(f'Unsupported version: {value}')
    parts = tuple(map(int, str(value).split('.')))
    return parts + (0,) * (4-len(parts))

def version_for_bound(target, bound, generation_wide):
    target_version = version(target)
    if generation_wide and str(bound).isdigit():
        return (target_version[0], 0, 0, 0)
    return target_version


def within(target, bounds, *, generation_wide=False):
    for key, operator in [('minimum', lambda a,b:a<b), ('maximum', lambda a,b:a>b)]:
        bound = bounds.get(key)
        if bound and operator(version_for_bound(target, bound, generation_wide), version(bound)):
            return False
    return True

def safe_path(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()): raise ValueError('Path outside module')
    return path

def flatten(data, prefix=''):
    result = set()
    if isinstance(data, dict):
        for key, value in data.items(): result |= flatten(value, f'{prefix}.{key}' if prefix else key)
    else: result.add(prefix)
    return result

def audit_documentation(root, manifest, add):
    """Check the repository-owned documentation conventions without parsing prose."""
    readme = root / 'README.md'
    english = root / 'README.en.md'
    for path, counterpart, label in ((readme, 'README.en.md', 'README_ES_MISSING'),
                                     (english, 'README.md', 'README_EN_MISSING')):
        if not path.exists():
            add('review', label, f'Falta {path.name}; consulta DOCUMENTATION.md')
            continue
        try:
            text = path.read_text(encoding='utf-8-sig')
        except UnicodeError as exc:
            add('error', 'README_ENCODING', f'{path.name}: {exc}')
            continue
        if counterpart not in text:
            add('review', 'README_LANGUAGE_LINK', f'{path.name} no enlaza a {counterpart}')
        manifest_url = f'https://github.com/foundryvtt-sinregistrar/{manifest.get("id", "")}/releases/latest/download/module.json'
        if manifest.get('id') and manifest_url not in text:
            add('review', 'README_MANIFEST', f'{path.name} no incluye el manifiesto de la última release')
    changelog = root / 'CHANGELOG.md'
    if not changelog.exists():
        add('review', 'CHANGELOG_MISSING', 'Falta CHANGELOG.md; consulta DOCUMENTATION.md')
        return
    try:
        text = changelog.read_text(encoding='utf-8-sig')
    except UnicodeError as exc:
        add('error', 'CHANGELOG_ENCODING', f'CHANGELOG.md: {exc}')
        return
    if not re.search(r'(?m)^# Changelog\s*$', text):
        add('review', 'CHANGELOG_TITLE', 'CHANGELOG.md debe comenzar con # Changelog')
    if not re.search(r'(?m)^## \[Unreleased\]\s*$', text):
        add('review', 'CHANGELOG_UNRELEASED', 'Falta la sección ## [Unreleased]')
    headings = list(re.finditer(r'(?m)^## \[([^\]]+)\](?:\s+-\s+.+)?\s*$', text))
    for index, heading in enumerate(headings):
        if heading.group(1) == 'Unreleased':
            continue
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        entry = text[heading.end():end]
        if not re.search(r'(?m)^### (Added|Changed|Fixed|Removed|Security)\s*$', entry):
            add('review', 'CHANGELOG_CATEGORY', f'La entrada [{heading.group(1)}] no tiene categoría editorial')

def audit(root, target, foundry, upstream, old=None):
    findings = []
    def add(level, code, text): findings.append({'level':level, 'code':code, 'message':text})
    try:
        manifest = load(root / 'module.json')
        if not isinstance(manifest, dict):
            raise ValueError('Se esperaba un objeto JSON')
    except (ValueError, UnicodeError) as exc:
        add('error', 'JSON_INVALID', f'module.json: {exc}')
        return {'status': 'ERROR', 'findings': findings}
    audit_documentation(root, manifest, add)
    systems = manifest.get('relationships', {}).get('systems', [])
    system = next((s for s in systems if s.get('id') == 'dnd5e'), None)
    if system is None: add('review', 'SYSTEM_UNDECLARED', 'No declara relationships.systems.dnd5e')
    for name, bounds, current in [('Foundry', manifest.get('compatibility', {}), foundry),
                                  ('DND5e', (system or {}).get('compatibility', {}), target)]:
        generation_wide = name == 'Foundry'
        if not within(current, bounds, generation_wide=generation_wide): add('error', 'VERSION_RANGE', f'{name} {current} fuera del rango declarado {bounds}')
        verified = bounds.get('verified')
        if not verified or version_for_bound(current, verified, generation_wide) > version(verified):
            add('review', 'UNVERIFIED', f'{name} {current}: verificación declarada {bounds.get("verified", "ausente")}')
    files = [p for p in root.rglob('*') if p.is_file() and '.git' not in p.parts and not p.is_symlink()]
    for path in files:
        if path.suffix == '.json':
            try: load(path)
            except (ValueError, UnicodeError) as exc: add('error', 'JSON_INVALID', f'{path.relative_to(root)}: {exc}')
    declared = manifest.get('scripts', []) + manifest.get('esmodules', []) + manifest.get('styles', [])
    declared += [x['path'] for x in manifest.get('languages', [])]
    declared += [x['path'] for x in manifest.get('packs', [])]
    for name in declared:
        if not safe_path(root, name).exists(): add('error', 'MISSING_FILE', f'Archivo declarado ausente: {name}')
    js = [p for p in files if p.suffix in ('.js', '.mjs')]
    for path in js:
        relative = str(path.relative_to(root))
        text = path.read_text(encoding='utf-8-sig')
        # Both classic scripts and modules are syntax-checked without execution.
        checked = subprocess.run(['node', '--input-type=commonjs' if relative in manifest.get('scripts', []) else '--input-type=module', '--check'], input=text, text=True, capture_output=True)
        if checked.returncode: add('error', 'JS_SYNTAX', f'{relative}: {checked.stderr[:500]}')
        for name in sorted(set(re.findall(r'systems/dnd5e/([\w./-]+\.(?:hbs|html|js|mjs|json))', text))):
            if not safe_path(upstream, name).exists(): add('review', 'UPSTREAM_PATH', f'{relative}: ruta no encontrada systems/dnd5e/{name}')
        if old:
            keys = set(re.findall(r'[\"\'](DND5E\.[\w.]+)[\"\']', text))
            old_keys = flatten(load(old/'lang/en.json'))
            new_keys = flatten(load(upstream/'lang/en.json'))
            for key in sorted(keys & (old_keys-new_keys)): add('review', 'REMOVED_I18N', f'{relative}: clave eliminada {key}')
    requires = manifest.get('relationships', {}).get('requires', [])
    babele = any(x.get('id') == 'babele' for x in requires)
    if babele: add('review', 'BABELE_COVERAGE', 'JSON validado; IDs, nombres, mappings y cobertura requieren los compendios originales y prueba Babele')
    if js: add('review', 'RUNTIME_PENDING', 'Sintaxis comprobada; hooks, APIs y comportamiento requieren prueba en Foundry')
    if manifest.get('packs'): add('review', 'PACK_RUNTIME', 'Rutas comprobadas; bases LevelDB y migraciones requieren importación en Foundry')
    external = [x['id'] for x in requires if x.get('id') != 'babele']
    if external: add('review', 'DEPENDENCIES', 'Dependencias no instaladas en esta auditoría: ' + ', '.join(external))
    status = 'ERROR' if any(f['level']=='error' for f in findings) else 'REVISAR' if findings else 'PASS ESTÁTICO'
    return {'id':manifest.get('id'), 'version':manifest.get('version'), 'type':'Babele + JavaScript' if babele else 'JavaScript/compendios', 'status':status, 'findings':findings}

def qa_markdown(report, reports):
    foundry = report['foundry']
    dnd5e = report['tag'].removeprefix('release-')
    prefix = f'qa-foundry-{foundry}-dnd5e-{dnd5e}-'
    rows = []
    for evidence in sorted(reports.glob(f'{prefix}*.json'), reverse=True):
        date = evidence.stem.removeprefix(prefix)
        summary = evidence.with_suffix('.md')
        if not summary.is_file():
            continue
        try:
            qa = load(evidence)
            if re.fullmatch(r'auto-[0-9a-f]{20}', date):
                counts = qa['counts']
                label = 'QA automatizada' if qa['status'] != 'retry' else 'QA automatizada (pendiente de reintento)'
                rows.append(f'| {qa["date"][:10]} | {label} | {counts["pass"]} | {counts["fail"]} | {counts["blocked"]} | '
                            f'[Informe]({summary.name}) · [JSON]({evidence.name}) |')
                continue
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
                continue
            runtime = qa['runtime']
            if (runtime['foundry'], runtime['dnd5e']) != (foundry, dnd5e):
                continue
            cycles = [('Ciclo inicial', qa, '')]
            if clean_cycle := qa.get('cleanReleaseCycle'):
                cycles.append(('Instalación limpia desde ZIP', clean_cycle, '#ciclo-con-los-siete-zip-publicados'))
            for candidate in qa.get('candidateCycles', []):
                cycles.append((candidate['label'], candidate, f'#{candidate["anchor"]}'))
            for label, cycle, anchor in cycles:
                root_run = cycle['runtime']
                if (root_run['foundry'], root_run['dnd5e']) != (foundry, dnd5e):
                    continue
                runs = [root_run, *(follow_up['runtime'] for follow_up in cycle.get('followUps', []))]
                counts = Counter(
                    case['status'] for run in runs if (run['foundry'], run['dnd5e']) == (foundry, dnd5e)
                    for case in run['results'] if case['id'] not in {'environment', 'cleanup'}
                )
                rows.append(f'| {date} | {label} | {counts["pass"]} | {counts["fail"]} | {counts["blocked"]} | '
                            f'[Informe]({summary.name}{anchor}) · [JSON]({evidence.name}) |')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f'Informe de QA omitido ({evidence.name}): {exc}')
    if not rows:
        return []
    return ['', '## QA funcional', '',
            'Cada informe indica las versiones de módulo, los casos iniciales y las comprobaciones adicionales de esa combinación.',
            '', '| Fecha del ciclo | Ejecución | Casos aprobados | Fallos | Bloqueados | Evidencia |',
            '|---|---|---:|---:|---:|---|', *rows]


def markdown(report, reports):
    lines = [f'# Compatibilidad Foundry {report["foundry"]} / D&D5e {report["tag"]}', '', f'Fecha UTC: {report["date"]}',
             f'Comparación de D&D5e: {report.get("previous") or "sin línea base"} → {report["tag"]}',
             '', 'Auditoría estática: PASS no acredita compatibilidad funcional. ERROR indica fallo de datos/rango; REVISAR requiere comprobación humana.',
             '', '| Repositorio | Tag publicado | Estado | Tipo | Commit |', '|---|---|---|---|---|']
    for r in report['modules']:
        channel = ' (preliminar)' if r['prerelease'] else ''
        lines.append(f'| {r["repo"]} | [{r["tag"]}]({r["release_url"]}){channel} | {r["status"]} | {r.get("type", "desconocido")} | {r.get("sha", "")[:12]} |')
    if report['system_out_of_range']:
        lines += ['', '**ERROR:** El manifiesto de D&D5e sitúa esta build de Foundry fuera de su rango declarado.']
    lines += qa_markdown(report, reports)
    for r in report['modules']:
        lines += ['', f'## {r["repo"]}']
        for f in r['findings']: lines.append(f'- **{f["code"]}**: ' + f['message'].replace('\n', ' ').replace('`', "'"))
    lines += ['', '## Límites', 'La auditoría se realiza sobre el código del tag publicado. Las pruebas del ZIP, Foundry, Babele y los compendios fuente forman parte del QA funcional.']
    return '\n'.join(lines)+'\n'


def run_audit(config, reports, *, force=False):
    foundry = foundry_release()
    release = api(f'repos/{config["upstream"]}/releases/latest')
    tag = release['tag_name']; target = tag.removeprefix('release-')
    version(target)
    target_state = {'tag': tag, 'foundry': foundry}
    state_path = reports/'state.json'; state = load(state_path) if state_path.exists() else {}
    stem = f'foundry-{foundry}-dnd5e-{target}'
    report_path = reports/f'{stem}.json'
    markdown_path = reports/f'{stem}.md'
    saved_report = load(report_path) if state == target_state and report_path.exists() and markdown_path.exists() else None
    saved_rows = {row['repo']: row for row in saved_report['modules']} if saved_report else {}

    module_releases = {}
    for repo in pages(f'users/{config["owner"]}/repos'):
        if repo['archived'] or repo['name'] in config['exclude']:
            continue
        name = repo['full_name']
        module_release = latest_published_release(name)
        if module_release:
            module_releases[name] = module_release

    pending = {}
    for name, module_release in module_releases.items():
        row = saved_rows.get(name)
        if force or not row or row.get('tag') != module_release['tag_name'] or row['status'] == 'ERROR DE AUDITORÍA':
            pending[name] = module_release

    outputs = {'changed': 'false', 'report': str(markdown_path), 'json_report': str(report_path),
               'tag': tag, 'foundry': foundry}
    if saved_report and not pending:
        if queue(saved_report, config['upstream'], reports):
            outputs['changed'] = 'true'
        print(f'Sin nuevas versiones publicadas para Foundry {foundry} / D&D5e {target}')
        return outputs, 0

    previous = saved_report['previous'] if saved_report else state.get('tag')
    if previous == tag:
        previous = None
    report = {'tag':tag, 'previous':previous, 'foundry':foundry, 'release_url':release['html_url'],
              'foundry_url':FOUNDRY_RELEASES + foundry, 'modules':[]}
    rows = {name: row for name, row in saved_rows.items() if name in module_releases}
    new_failure = False
    failed = False
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp); upstream = temp/'upstream'; report['upstream_sha'] = clone(config['upstream'], tag, upstream)
        system = load(upstream/'system.json')
        report['system_out_of_range'] = not within(foundry, system.get('compatibility', {}), generation_wide=True)
        old = None
        if previous:
            old = temp/'old'; clone(config['upstream'], previous, old)
        for name, module_release in sorted(pending.items()):
            module_tag = module_release['tag_name']
            row = {'repo':name, 'tag':module_tag, 'release_url':module_release['html_url'], 'prerelease':module_release['prerelease']}
            try:
                root = temp/'modules'/name.split('/')[-1]; row['sha'] = clone(name, module_tag, root)
                if not (root/'module.json').exists():
                    row.update(status='NO APLICA', findings=[{'code':'NO_MANIFEST','message':'Sin module.json en raíz del tag', 'level':'info'}])
                else:
                    row.update(audit(root, target, foundry, upstream, old))
            except Exception as exc:
                failed = True
                message = str(exc).replace(str(temp), '<temporal>')
                print(f'Auditoría pendiente de {name} {module_tag}: {message}')
                previous_row = saved_rows.get(name, {})
                if previous_row.get('tag') == module_tag and previous_row.get('status') == 'ERROR DE AUDITORÍA':
                    continue
                new_failure = True
                row.update(status='ERROR DE AUDITORÍA', findings=[{'code':'AUDIT_FAILED','message':message, 'level':'error'}])
            rows[name] = row

    report['modules'] = [rows[name] for name in sorted(rows)]
    outputs['pending'] = str(failed).lower()
    outputs['new_failure'] = str(new_failure).lower()
    if saved_report and not force and report == {key: value for key, value in saved_report.items() if key != 'date'}:
        return outputs, 2 if failed else 0

    report['date'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    reports.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    content = markdown(report, reports)
    markdown_path.write_text(content, encoding='utf-8')
    state_path.write_text(json.dumps(target_state)+'\n', encoding='utf-8')
    if not failed:
        queue(report, config['upstream'], reports)
    outputs['changed'] = 'true'
    print(content)
    return outputs, 2 if failed else 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='config/settings.json')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    outputs, status = run_audit(load(Path(args.config)), Path('reports'), force=args.force)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
            out.writelines(f'{key}={value}\n' for key, value in outputs.items())
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as out:
            if outputs['changed'] == 'true':
                out.write(Path(outputs['report']).read_text(encoding='utf-8'))
            elif outputs.get('pending') == 'true':
                out.write('La auditoría sigue pendiente para módulos con un error ya registrado.\n')
            else:
                out.write('Sin nuevas versiones publicadas.\n')
    return status

if __name__ == '__main__': raise SystemExit(main())
