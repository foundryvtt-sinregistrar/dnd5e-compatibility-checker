"""Run pending public release checks in a disposable, licensed local Foundry."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from check import load, markdown
from qa_requests import fingerprint

WORLD = 'qa-compat-14371-612'
DEPENDENCIES = ('babele', 'lib-wrapper', 'dnd-players-handbook', 'patrol', 'foundryvtt-es')
TRANSLATION_SOURCES = {
    case['module']: case['pack'].split('.')[0] for case in load(ROOT / 'qa/translation-cases.json')
}
SCENARIOS = {
    'dnd5e-2024-cleric-domains', 'dnd5e-2024-wizard-schools', 'dnd5e-death-token-effects',
    'dnd5e-durability-crafting', 'dnd5e-spell-advancement', 'patrol-intelligence', 'translate-dnd5e-sdr2-es',
    *TRANSLATION_SOURCES,
}
LICENSED_SOURCES = sorted(set(TRANSLATION_SOURCES.values()) - set(DEPENDENCIES) - SCENARIOS)
ORIGIN = 'git@github-foundryvtt:foundryvtt-sinregistrar/dnd5e-compatibility-checker.git'
OWNER = 'foundryvtt-sinregistrar/'


class Retry(Exception):
    """Local or upstream prerequisite that may become available on a later pass."""


def command(*args, cwd=None, timeout=180, check=True, **kwargs):
    return subprocess.run(args, cwd=cwd, timeout=timeout, check=check, **kwargs)


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def validate(request):
    if not re.fullmatch(r'\d+\.\d+', request['foundry']):
        raise ValueError('Build de Foundry no válida')
    if request['system']['repo'] != 'foundryvtt/dnd5e' or not re.fullmatch(
            r'release-\d+\.\d+\.\d+', request['system']['tag']):
        raise ValueError('Release de sistema no válida')
    ids = set()
    for row in request['modules']:
        if not (re.fullmatch(r'[a-z0-9][a-z0-9-]*', row['id'])
                and re.fullmatch(OWNER + r'[A-Za-z0-9_.-]+', row['repo'])
                and re.fullmatch(r'[A-Za-z0-9_.+-]+', row['tag']) and row['id'] not in ids):
            raise ValueError('Identificador o release de módulo no válido')
        ids.add(row['id'])


def download(url):
    return urlopen(Request(url, headers={'User-Agent': 'Foundry-compatibility-QA'}), timeout=60)


def select_zip(release, package_id, tag):
    choices = [asset for asset in release['assets'] if asset['name'].lower().endswith('.zip')]
    for name in (f'{package_id}.zip', f'{package_id}-{tag}.zip'):
        exact = [asset for asset in choices if asset['name'] == name]
        if len(exact) == 1:
            return exact[0]
    if len(choices) == 1:
        return choices[0]
    if choices and choices[0].get('digest') and len({asset.get('digest') for asset in choices}) == 1:
        return choices[0]
    raise Retry(f'ZIP de release ausente o ambiguo para {package_id} ({tag}).')


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def release_zip(cache, row, package_id):
    identity = hashlib.sha256(f'{row["repo"]}:{row["tag"]}:{row["sha"]}'.encode()).hexdigest()
    record = cache / f'{identity}.json'
    archive = record.with_suffix('.zip')
    if record.is_file() and archive.is_file():
        evidence = load(record)
        if sha256(archive) == evidence['sha256']:
            return archive, evidence
    tag = quote(row['tag'], safe='')
    try:
        with download(f'https://api.github.com/repos/{row["repo"]}/releases/tags/{tag}') as response:
            release = json.load(response)
        if release['draft'] or release['tag_name'] != row['tag']:
            raise Retry(f'Release publicada no disponible para {package_id} ({tag}).')
        asset = select_zip(release, package_id, row['tag'])
        url = f'https://github.com/{row["repo"]}/releases/download/{tag}/{quote(asset["name"], safe="")}'
        partial = archive.with_suffix('.part')
        try:
            with download(url) as source, partial.open('wb') as target:
                shutil.copyfileobj(source, target)
            digest = sha256(partial)
            published = asset.get('digest')
            if published and published != f'sha256:{digest}':
                raise Retry(f'SHA-256 incorrecto para {package_id} ({tag}).')
            if partial.stat().st_size != asset['size']:
                raise Retry(f'ZIP incompleto para {package_id} ({tag}).')
            partial.replace(archive)
        finally:
            partial.unlink(missing_ok=True)
    except (URLError, HTTPException, ConnectionError, TimeoutError) as error:
        raise Retry(f'No se pudo descargar la release pública de {package_id} ({tag}).') from error
    evidence = {'url': url, 'sha256': digest, 'publishedDigest': published}
    save(record, evidence)
    return archive, evidence


def install(archive, target, manifest, version):
    with zipfile.ZipFile(archive) as source:
        names = source.namelist()
        prefix = '' if manifest in names else f'{target.name}/'
        if f'{prefix}{manifest}' not in names:
            raise ValueError(f'No se encontró {manifest} en el ZIP de {target.name}')
        data = json.loads(source.read(f'{prefix}{manifest}').decode('utf-8-sig'))
        if data['id'] != target.name or data['version'] != version:
            raise ValueError(f'El manifiesto de {target.name} difiere de la versión auditada {version}')
        for member in source.infolist():
            if not member.filename.startswith(prefix):
                continue
            name = member.filename.removeprefix(prefix)
            parts = PurePosixPath(name).parts
            if not parts or member.is_dir():
                continue
            if any(part in ('/', '..') or ':' in part or '\\' in part for part in parts):
                raise ValueError(f'Ruta no válida dentro del ZIP de {target.name}')
            dest = target.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with source.open(member) as content, dest.open('xb') as output:
                shutil.copyfileobj(content, output)


def result(case, status, detail):
    return {'id': case, 'status': status, 'detail': detail}


def wait_foundry(origin):
    for _ in range(120):
        try:
            with urlopen(origin + '/join', timeout=2):
                return
        except OSError:
            time.sleep(1)
    raise Retry('Foundry no arrancó en el puerto local de QA.')


def prepare_core(version, config, work):
    image = f'felddy/foundryvtt:{version}'
    archive = Path(config['foundryCache']) / f'foundryvtt-{version}.zip'
    if command('docker', 'image', 'inspect', image, stdout=subprocess.DEVNULL,
               stderr=subprocess.DEVNULL, check=False).returncode:
        if command('docker', 'pull', image, check=False, timeout=600).returncode:
            raise Retry(f'La imagen de Docker para Foundry {version} aún no está disponible.')
    if not archive.is_file():
        env_file = config.get('downloadEnvFile')
        if not env_file or not Path(env_file).is_file():
            raise Retry(f'Falta el ZIP con licencia de Foundry {version} en la caché local.')
        compose = command('docker', 'compose', '--env-file', env_file, '-f', '-', 'config', '--environment',
                          input='services: {qa: {image: felddy/foundryvtt}}\n', encoding='utf-8',
                          capture_output=True, check=False)
        values = dict(line.split('=', 1) for line in compose.stdout.splitlines() if '=' in line)
        credentials = {name.lower(): values.get(name) for name in ('FOUNDRY_USERNAME', 'FOUNDRY_PASSWORD')}
        if compose.returncode or not all(credentials.values()):
            raise Retry('No están disponibles las credenciales locales de descarga de Foundry.')
        secret = work / 'download.json'
        save(secret, credentials)
        # This container only uses the vendor downloader. The QA world and modules are absent.
        downloader = f'foundry-qa-download-{uuid.uuid4().hex[:12]}'
        try:
            completed = command(
                'docker', 'run', '--rm', '--name', downloader,
                '--mount', f'type=bind,source={archive.parent},target=/data/container_cache',
                '--mount', f'type=bind,source={secret},target=/run/secrets/config.json,readonly',
                image, '-e', 'process.exit(0)', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                check=False, timeout=600,
            )
        finally:
            command('docker', 'rm', '-f', downloader, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            secret.unlink(missing_ok=True)
        if completed.returncode or not archive.is_file():
            raise Retry(f'Foundry {version} requiere una descarga con licencia en la caché local.')
    return image, archive


def run_suite(request, config, work, evidence):
    template = Path(config['templateData'])
    cache = Path(config['workRoot']) / 'release-cache'
    cache.mkdir(exist_ok=True)
    foundry_version = request['foundry']
    dnd5e_version = request['system']['tag'].removeprefix('release-')
    data = work / 'data'
    case_results = evidence['cases']
    image, core = prepare_core(foundry_version, config, work)
    evidence['core'] = {'image': image, 'sha256': sha256(core)}
    (data / 'Config').mkdir(parents=True)
    for name in ('license.json', 'options.json'):
        shutil.copyfile(template / 'Config' / name, data / 'Config' / name)
    options_path = data / 'Config/options.json'
    options = load(options_path)
    options.update(world=WORLD, upnp=False, language='es.foundryvtt-es', telemetry=False, noBackups=True)
    save(options_path, options)
    shutil.copytree(template / 'Data/worlds' / WORLD, data / 'Data/worlds' / WORLD)
    for package_id in (*DEPENDENCIES, *LICENSED_SOURCES):
        source = template / 'Data/modules' / package_id
        if package_id in LICENSED_SOURCES and not (source / 'module.json').is_file():
            evidence['status'] = 'retry'
            continue
        evidence['dependencies'][package_id] = load(source / 'module.json')['version']
        shutil.copytree(source, data / 'Data/modules' / package_id)
    evidence['patrolBundleSha256'] = sha256(data / 'Data/modules/patrol/index.js')
    cache_dir = data / 'container_cache'
    cache_dir.mkdir()
    shutil.copyfile(core, cache_dir / core.name)
    scripts = data / 'Data/qa-reports/compatibility-cycle'
    scripts.mkdir(parents=True)
    for name in ('foundry-runtime.mjs', 'patrol-regions.mjs'):
        shutil.copyfile(ROOT / 'qa' / name, scripts / name)

    system = request['system']
    archive, evidence['systemAsset'] = release_zip(cache, system, 'dnd5e')
    install(archive, data / 'Data/systems/dnd5e', 'system.json', dnd5e_version)
    for row in request['modules']:
        package_id = row['id']
        try:
            archive, asset = release_zip(cache, row, package_id)
            install(archive, data / 'Data/modules' / package_id, 'module.json', row['version'])
            evidence['assets'][package_id] = asset
        except (Retry, ValueError, zipfile.BadZipFile) as error:
            shutil.rmtree(data / 'Data/modules' / package_id, ignore_errors=True)
            status = 'blocked' if isinstance(error, Retry) else 'fail'
            case_results.append(result(f'zip/{package_id}', status, str(error)))
            if status == 'blocked':
                evidence['status'] = 'retry'
    for package_id in sorted(SCENARIOS - {row['id'] for row in request['modules']}):
        case_results.append(result(f'zip/{package_id}', 'blocked', 'El módulo no figura en la auditoría estática.'))

    port = int(config['port'])
    container = f'foundry-qa-cycle-{uuid.uuid4().hex[:12]}'
    origin = f'http://127.0.0.1:{port}'
    try:
        started = command(
            'docker', 'run', '--rm', '-d', '--name', container, '--hostname', config['hostname'],
            '--publish', f'127.0.0.1:{port}:30000', '--mount', f'type=bind,source={data},target=/data',
            '--env', 'CONTAINER_PRESERVE_CONFIG=true', '--env', 'FOUNDRY_IP_DISCOVERY=false',
            image, stdout=subprocess.DEVNULL, check=False,
        )
        if started.returncode:
            raise Retry('Docker no pudo iniciar el contenedor dedicado de QA.')
        wait_foundry(origin)
        output = work / 'browser.json'
        command(config['node'], str(ROOT / 'qa/browser-cycle.mjs'), origin,
                foundry_version, dnd5e_version, str(output), check=False, timeout=480)
        if not output.is_file():
            raise Retry('El navegador no produjo evidencia funcional.')
        browser = load(output)
        if browser.get('retry'):
            raise Retry(browser['retry'])
        evidence['runtime'] = browser['runtime']
        evidence['patrol'] = browser['patrol']
        for run in (browser['runtime'], browser['patrol']):
            case_results.extend(case for case in run['results']
                                if case['id'] not in {'environment', 'cleanup'} or case['status'] != 'pass')
        for row in request['modules']:
            package_id = row['id']
            if package_id not in evidence['assets']:
                continue
            module = browser['installed'].get(package_id, {})
            valid = module.get('version') == row['version']
            source = TRANSLATION_SOURCES.get(package_id)
            if package_id in SCENARIOS and (not source or source in evidence['dependencies'] or source in evidence['assets']):
                valid = valid and module.get('active')
            evidence['assets'][package_id]['loaded'] = bool(valid)
            if not valid:
                case_results.append(result(f'foundry/{package_id}', 'fail', 'Versión o activación incorrecta en Foundry.'))
    except Retry:
        command('docker', 'logs', '--tail', '30', container, check=False)
        raise
    finally:
        command('docker', 'rm', '-f', container, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def render(evidence, static_name):
    request = evidence['request']
    counts = evidence['counts']
    rows = [
        f'# QA automatizada de Foundry {request["foundry"]} / D&D5e {request["system"]["tag"]}',
        '', f'Ejecución UTC · {evidence["date"]}', f'Identificador · `{fingerprint(request)}`',
        '', f'[Auditoría estática]({static_name}.md)',
        '', f'**{counts["pass"]} aprobados · {counts["fail"]} fallidos · {counts["blocked"]} bloqueados**',
    ]
    if evidence['status'] == 'retry':
        rows += ['', 'La tarea local reintentará esta combinación pendiente.']
    if evidence.get('patrolBundleSha256'):
        digest = evidence['patrolBundleSha256']
        rows += ['', f'Patrol {evidence["dependencies"]["patrol"]} usa la copia de QA con la hoja cualificada. '
                 f'SHA-256 de `index.js` · `{digest}`.']
    rows += ['', '## Escenarios y bloqueos', '',
             '| Caso | Resultado | Detalle |', '|---|---|---|']
    for case in evidence['cases']:
        detail = json.dumps(case['detail'], ensure_ascii=False) if isinstance(case['detail'], dict) else case['detail']
        detail = detail.replace('|', r'\|').replace('\n', ' ')
        rows.append(f'| {case["id"]} | {case["status"]} | {detail} |')
    rows += ['', '## Versiones y ZIP', '',
             'La cobertura «Escenarios» indica que el ciclo incluye una prueba en juego para el módulo. '
             'La columna de SHA-256 identifica cada ZIP instalado.', '',
             '| Módulo | Versión | Cobertura | SHA-256 |', '|---|---|---|---|']
    for row in request['modules']:
        package_id = row['id']
        asset = evidence['assets'].get(package_id, {})
        scope = 'Escenarios' if package_id in SCENARIOS else 'Instalación'
        digest = f'`{asset["sha256"]}`' if asset else 'Pendiente'
        rows.append(f'| {package_id} | {row["version"]} | {scope} | {digest} |')
    return '\n'.join(rows) + '\n'


def pending(reports):
    for path in sorted((reports / 'qa-requests').glob('*.json'), key=lambda path: (load(path)['date'], path.name)):
        request = load(path)
        request.pop('date')
        ident = fingerprint(request)
        validate(request)
        if path.stem != ident:
            raise ValueError('La solicitud de QA no coincide con su huella')
        target = request['system']['tag'].removeprefix('release-')
        static = f'foundry-{request["foundry"]}-dnd5e-{target}'
        path = reports / f'qa-{static}-auto-{ident}.json'
        previous = load(path) if path.exists() else {}
        if previous.get('status') != 'complete':
            yield request, static, path, previous


def execute(request, config, work):
    evidence = {'date': datetime.now(timezone.utc).isoformat(), 'request': request, 'status': 'complete',
                'assets': {}, 'dependencies': {}, 'cases': []}
    with tempfile.TemporaryDirectory(prefix='runtime-', dir=work) as runtime:
        try:
            run_suite(request, config, Path(runtime), evidence)
        except (Retry, subprocess.TimeoutExpired) as error:
            evidence['status'] = 'retry'
            detail = str(error) if isinstance(error, Retry) else 'Tiempo de espera agotado en el ciclo local.'
            evidence['cases'].append(result('entorno', 'blocked', detail))
        except (ValueError, zipfile.BadZipFile) as error:
            evidence['cases'].append(result('instalación', 'fail', str(error)))
        except OSError as error:
            print(f'Error local en QA: {error}', file=sys.stderr)
            evidence['status'] = 'retry'
            evidence['cases'].append(result('entorno', 'blocked', 'Error local de acceso a los archivos o a Docker.'))
    counts = Counter(case['status'] for case in evidence['cases'])
    evidence['counts'] = {status: counts[status] for status in ('pass', 'fail', 'blocked')}
    return evidence


def blockers(evidence):
    return [(case['id'], case['detail']) for case in evidence.get('cases', ()) if case['status'] == 'blocked']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--local-reports', type=Path, help='Usar una copia de reports y guardar allí, sin push.')
    args = parser.parse_args()
    config = load(args.config)
    work_root = Path(config['workRoot'])
    work_root.mkdir(parents=True, exist_ok=True)
    os.environ['GIT_TERMINAL_PROMPT'] = '0'
    with tempfile.TemporaryDirectory(prefix='cycle-', dir=work_root) as directory:
        work = Path(directory)
        checkout = work / 'checkout'
        if args.local_reports:
            reports = args.local_reports.resolve()
        else:
            command('git', 'clone', '--quiet', '--depth=1', '--branch', 'main', ORIGIN, str(checkout))
            reports = checkout / 'reports'
        outbox = work_root / 'outbox'
        outbox.mkdir(exist_ok=True)
        published = {}
        for request, static, path, previous in pending(reports):
            cached = outbox / path.name
            evidence = load(cached) if not args.local_reports and cached.exists() else execute(request, config, work)
            print(f'{path.stem}: {evidence["status"]} {evidence["counts"]}', flush=True)
            # Do not publish the same operational blocker on every poll.
            if evidence['status'] == 'retry' and blockers(evidence) == blockers(previous):
                continue
            if not args.local_reports and not cached.exists():
                partial = cached.with_suffix('.tmp')
                save(partial, evidence)
                partial.replace(cached)
            save(path, evidence)
            path.with_suffix('.md').write_text(render(evidence, static), encoding='utf-8')
            static_report = load(reports / f'{static}.json')
            (reports / f'{static}.md').write_text(markdown(static_report, reports), encoding='utf-8')
            published[cached] = evidence['counts']
        if published and not args.local_reports:
            command('git', 'add', '--', 'reports', cwd=checkout)
            detail = '\n'.join(f'{path.stem}: {counts["pass"]} aprobados, {counts["fail"]} fallos, '
                               f'{counts["blocked"]} bloqueados.' for path, counts in published.items())
            command('git', '-c', 'user.name=Foundry QA', '-c', 'user.email=foundry-qa@users.noreply.github.com',
                    'commit', '-m', 'Publicar resultados del ciclo funcional de Foundry', '-m', detail, cwd=checkout)
            command('git', 'push', 'origin', 'HEAD:main', cwd=checkout)
            for path in published:
                path.unlink(missing_ok=True)
        if not published:
            print('Sin nuevos resultados de QA para publicar.', flush=True)


if __name__ == '__main__':
    main()
