import hashlib
import json


def snapshot(report, upstream):
    """Keep the original versions available even if a later audit supersedes them."""
    return {
        'foundry': report['foundry'],
        'system': {'repo': upstream, 'tag': report['tag'], 'sha': report['upstream_sha']},
        'modules': [
            {key: row[key] for key in ('repo', 'id', 'tag', 'version', 'sha')}
            for row in sorted(report['modules'], key=lambda row: row['repo'])
            if row.get('id')
        ],
    }


def fingerprint(request):
    return hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()[:20]


def queue(report, upstream, reports):
    request = snapshot(report, upstream)
    directory = reports / 'qa-requests'
    path = directory / f'{fingerprint(request)}.json'
    if not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({**request, 'date': report['date']}, indent=2) + '\n', encoding='utf-8')
        return True
    return False
