"""Optionally publish one issue per Foundry/D&D5e version pair."""
import json, os, urllib.request
from pathlib import Path
from check import API, pages
repo = os.environ['GH_REPO']; tag = os.environ['TAG']; foundry = os.environ['FOUNDRY']
marker = f'<!-- dnd5e-compatibility:{foundry}:{tag} -->'
body = marker + '\n' + Path(os.environ['REPORT']).read_text(encoding='utf-8')
if len(body) > 60000:
    body = marker + '\nInforme demasiado extenso: consulte el archivo ' + os.environ['REPORT'] + ' en el repositorio y el artefacto de Actions.'
existing = next((i for i in pages(f'repos/{repo}/issues?state=all') if marker in (i.get('body') or '') and 'pull_request' not in i), None)
if existing and existing['body'] == body:
    print(existing['html_url'])
    raise SystemExit(0)
path = f'repos/{repo}/issues' + (f'/{existing["number"]}' if existing else '')
request = urllib.request.Request(API + path,
    data=json.dumps({'title':f'Compatibilidad Foundry {foundry} / D&D5e {tag}', 'body':body}).encode(),
    headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'], 'Accept':'application/vnd.github+json', 'User-Agent':'dnd5e-compatibility-checker'},
    method='PATCH' if existing else 'POST')
with urllib.request.urlopen(request, timeout=60) as response: print(json.load(response)['html_url'])
