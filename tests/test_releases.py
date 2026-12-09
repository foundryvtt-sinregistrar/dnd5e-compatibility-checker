import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check import latest_published_release, latest_stable_foundry, load, run_audit


class ReleaseSourceTests(unittest.TestCase):
    def test_select_latest_foundry_stable(self):
        html = """
        <li class="article release flexrow"><a href="/releases/15.400">Release</a><span class="release-tag testing">Testing</span></li>
        <li class="article release flexrow"><a href="/releases/14.370">Release</a><span class="release-tag stable">Stable</span></li>
        <li class="article release flexrow"><a href="/releases/14.371">Release</a><span class="release-tag stable">Stable</span></li>
        """
        self.assertEqual(latest_stable_foundry(html), '14.371')
        with self.assertRaises(RuntimeError):
            latest_stable_foundry('<html>Unexpected response</html>')

    def test_module_release_selection_ignores_drafts_and_accepts_prereleases(self):
        releases = [
            {'tag_name': 'v2.0.0', 'id': 3, 'published_at': None, 'draft': True, 'prerelease': False},
            {'tag_name': 'v1.0.0', 'id': 1, 'published_at': '2026-01-01', 'draft': False, 'prerelease': False},
            {'tag_name': 'v1.1.0', 'id': 2, 'published_at': '2026-02-01', 'draft': False, 'prerelease': True},
        ]
        with patch('check.pages', return_value=releases):
            self.assertEqual(latest_published_release('owner/module')['tag_name'], 'v1.1.0')


class ReleaseAuditTests(unittest.TestCase):
    @staticmethod
    def release(tag):
        return {'tag_name': tag, 'html_url': f'https://example.com/releases/{tag}', 'prerelease': False}

    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.reports = Path(temp) / 'reports'
        self.reports.mkdir()
        (self.reports / 'state.json').write_text('{"tag":"release-6.1.2"}', encoding='utf-8')
        self.config = {'owner': 'owner', 'upstream': 'upstream/dnd5e', 'exclude': []}
        self.foundry = self.enterContext(patch('check.foundry_release', return_value='14.371'))
        self.dnd5e = self.enterContext(patch('check.api', return_value=self.release('release-6.1.2')))
        repos = [{'name': name, 'full_name': f'owner/{name}', 'archived': False} for name in ['a', 'b', 'unpublished']]
        self.enterContext(patch('check.pages', return_value=repos))
        self.releases = {'owner/a': self.release('v1'), 'owner/b': self.release('v1')}
        self.enterContext(patch('check.latest_published_release', side_effect=self.releases.get))
        self.fail_repos = set()

        def clone(repo, tag, destination):
            if repo in self.fail_repos:
                raise RuntimeError(f'No se pudo clonar {destination}')
            destination.mkdir(parents=True)
            if repo == self.config['upstream']:
                (destination / 'system.json').write_text('{"compatibility":{"maximum":"14"}}', encoding='utf-8')
            else:
                (destination / 'module.json').write_text('{}', encoding='utf-8')
            return f'sha-{tag}'

        self.clone = self.enterContext(patch('check.clone', side_effect=clone))
        def audit(root, *args):
            return {'id': root.name, 'version': '1.0', 'status': 'PASS ESTÁTICO', 'findings': []}

        self.enterContext(patch('check.audit', side_effect=audit))
        self.enterContext(patch('builtins.print'))

    def module_clones(self):
        return [(call.args[0], call.args[1]) for call in self.clone.call_args_list if call.args[0].startswith('owner/')]

    def test_skip_same_versions_and_audit_only_updated_tag(self):
        outputs, status = run_audit(self.config, self.reports)
        self.assertEqual(status, 0)
        self.assertEqual(self.module_clones(), [('owner/a', 'v1'), ('owner/b', 'v1')])
        self.assertFalse(load(Path(outputs['json_report']))['system_out_of_range'])
        self.clone.reset_mock()
        outputs, _ = run_audit(self.config, self.reports)
        self.assertEqual(outputs['changed'], 'false')
        self.clone.assert_not_called()

        self.releases['owner/a'] = self.release('v2')
        outputs, _ = run_audit(self.config, self.reports)
        self.assertEqual(self.module_clones(), [('owner/a', 'v2')])
        rows = load(Path(outputs['json_report']))['modules']
        self.assertEqual([(row['repo'], row['tag']) for row in rows], [('owner/a', 'v2'), ('owner/b', 'v1')])
        requests = [load(path) for path in (self.reports / 'qa-requests').glob('*.json')]
        self.assertEqual(len(requests), 2)
        self.assertEqual({row['modules'][0]['tag'] for row in requests}, {'v1', 'v2'})

    def test_new_core_or_system_and_force_reaudit_all(self):
        run_audit(self.config, self.reports)
        self.clone.reset_mock()
        self.foundry.return_value = '14.372'
        foundry, _ = run_audit(self.config, self.reports)
        self.assertEqual(self.module_clones(), [('owner/a', 'v1'), ('owner/b', 'v1')])
        self.assertIn('foundry-14.372-', foundry['report'])

        self.clone.reset_mock()
        self.dnd5e.return_value = self.release('release-6.1.3')
        dnd5e, _ = run_audit(self.config, self.reports)
        self.assertEqual(self.module_clones(), [('owner/a', 'v1'), ('owner/b', 'v1')])
        self.assertEqual(load(Path(dnd5e['json_report']))['previous'], 'release-6.1.2')
        self.assertTrue(Path(foundry['report']).is_file())

        self.clone.reset_mock()
        run_audit(self.config, self.reports, force=True)
        self.assertEqual(self.module_clones(), [('owner/a', 'v1'), ('owner/b', 'v1')])
        requests = [load(path) for path in (self.reports / 'qa-requests').glob('*.json')]
        self.assertEqual(len(requests), 3)
        self.assertEqual({(row['foundry'], row['system']['tag']) for row in requests},
                         {('14.371', 'release-6.1.2'), ('14.372', 'release-6.1.2'), ('14.372', 'release-6.1.3')})

    def test_links_functional_results_for_the_same_version_pair(self):
        def record(stem, foundry, dnd5e, follow_ups=None, clean=None, candidates=None):
            path = self.reports / f'{stem}.json'
            path.write_text(json.dumps({'runtime': {
                'foundry': foundry,
                'dnd5e': dnd5e,
                'results': [
                    {'id': 'environment', 'status': 'pass'},
                    {'id': 'action', 'status': 'pass'},
                    {'id': 'translation', 'status': 'blocked'},
                    {'id': 'cleanup', 'status': 'pass'},
                ],
            }, 'followUps': follow_ups or [], 'cleanReleaseCycle': clean,
                'candidateCycles': candidates or []}), encoding='utf-8')
            path.with_suffix('.md').write_text('# QA', encoding='utf-8')

        match = 'qa-foundry-14.371-dnd5e-6.1.2-2026-12-09'
        other = 'qa-foundry-14.372-dnd5e-6.1.2-2026-12-09'
        mismatch = 'qa-foundry-14.371-dnd5e-6.1.2-2026-12-10'
        clean = {'runtime': {'foundry': '14.371', 'dnd5e': '6.1.2', 'results': [
            {'id': 'action', 'status': 'pass'},
        ]}, 'followUps': [{'runtime': {'foundry': '14.371', 'dnd5e': '6.1.2', 'results': [
            {'id': 'patrol-area', 'status': 'fail'},
        ]}}], 'recheckAfterPatch': {'runtime': {'foundry': '14.371', 'dnd5e': '6.1.2', 'results': [
            {'id': 'patrol-area', 'status': 'pass'},
        ]}}}
        record(match, '14.371', '6.1.2', [
            {'runtime': {'foundry': '14.371', 'dnd5e': '6.1.2', 'results': [
                {'id': 'patrol-area', 'status': 'pass'},
                {'id': 'cleanup', 'status': 'pass'},
            ]}},
            {'runtime': {'foundry': '14.372', 'dnd5e': '6.1.2', 'results': [
                {'id': 'patrol-edge', 'status': 'fail'},
            ]}},
        ], clean=clean, candidates=[{
            'label': 'ZIP candidato de Escuelas de Mago', 'anchor': 'zip-candidato-de-escuelas-de-mago',
            'runtime': {'foundry': '14.371', 'dnd5e': '6.1.2', 'results': [
                {'id': 'wizard-label', 'status': 'pass'}, {'id': 'cleanup', 'status': 'pass'},
            ]},
        }])
        record(other, '14.372', '6.1.2')
        record(mismatch, '14.371', '6.1.3')
        automated = 'qa-foundry-14.371-dnd5e-6.1.2-auto-12345678901234567890'
        auto_path = self.reports / f'{automated}.json'
        auto_path.write_text(json.dumps({'date': '2026-12-09T14:00:00Z', 'status': 'complete',
                                        'counts': {'pass': 12, 'fail': 0, 'blocked': 0}}), encoding='utf-8')
        auto_path.with_suffix('.md').write_text('# QA automática', encoding='utf-8')

        outputs, status = run_audit(self.config, self.reports, force=True)
        self.assertEqual(status, 0)
        rendered = Path(outputs['report']).read_text(encoding='utf-8')
        self.assertIn(f'| 2026-12-09 | Ciclo inicial | 2 | 0 | 1 | [Informe]({match}.md) · [JSON]({match}.json) |', rendered)
        self.assertIn(f'| 2026-12-09 | Instalación limpia desde ZIP | 1 | 1 | 0 | '
                      f'[Informe]({match}.md#ciclo-con-los-siete-zip-publicados) · [JSON]({match}.json) |', rendered)
        self.assertIn(f'| 2026-12-09 | ZIP candidato de Escuelas de Mago | 1 | 0 | 0 | '
                      f'[Informe]({match}.md#zip-candidato-de-escuelas-de-mago) · [JSON]({match}.json) |', rendered)
        self.assertNotIn(other, rendered)
        self.assertNotIn(mismatch, rendered)
        self.assertIn(f'| 2026-12-09 | QA automatizada | 12 | 0 | 0 | [Informe]({automated}.md)', rendered)

    def test_first_failure_is_reported_once_and_only_pending_module_retries(self):
        self.fail_repos.add('owner/b')
        first, status = run_audit(self.config, self.reports)
        self.assertEqual((first['changed'], first['new_failure'], status), ('true', 'true', 2))
        self.assertFalse((self.reports / 'qa-requests').exists())

        self.clone.reset_mock()
        retry, status = run_audit(self.config, self.reports)
        self.assertEqual((retry['changed'], retry['new_failure'], status), ('false', 'false', 2))
        self.assertEqual(self.module_clones(), [('owner/b', 'v1')])

        self.clone.reset_mock()
        self.fail_repos.clear()
        success, status = run_audit(self.config, self.reports)
        self.assertEqual((success['changed'], success['pending'], status), ('true', 'false', 0))
        self.assertEqual(self.module_clones(), [('owner/b', 'v1')])
