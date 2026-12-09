"""Replay a single module release against the checker on the simulation branch."""
import subprocess

import check

REPOSITORY = 'foundryvtt-sinregistrar/translate-dnd5e-wizard-schools-2024-es'
BRANCH = 'qa/simulacion-regresion-wizard-v1.14.3'
COMMIT = '3a6513de0b4eac41bfc5baf1bc0d9789f55f7768'
TAG = 'v1.14.3'

published_release = check.latest_published_release
clone_release = check.clone


def release(repo):
    if repo != REPOSITORY:
        return published_release(repo)
    return {'tag_name': TAG, 'prerelease': True, 'html_url': f'https://github.com/{repo}/commit/{COMMIT}'}


def clone(repo, ref, destination):
    if (repo, ref) != (REPOSITORY, TAG):
        return clone_release(repo, ref, destination)
    subprocess.run(['git', 'clone', '--quiet', '--depth=1', '--branch', BRANCH,
                    f'https://github.com/{repo}.git', str(destination)], check=True)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=destination, text=True).strip()
    if revision != COMMIT:
        raise RuntimeError(f'La rama de simulación cambió de commit: {revision}')
    return revision


check.latest_published_release = release
check.clone = clone
check.main()
