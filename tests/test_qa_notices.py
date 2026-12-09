import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import notify_qa


class RegressionNoticesTests(unittest.TestCase):
    repo = 'owner/checker'
    branch = 'qa/simulation'

    def setUp(self):
        self.reports = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def report(self, identity, data):
        path = self.reports / f'qa-foundry-14.371-dnd5e-6.1.2-auto-{identity}.json'
        path.write_text(json.dumps(data), encoding='utf-8')
        summary = path.with_suffix('.md')
        summary.write_text('# QA\n\nResultados.\n', encoding='utf-8')
        return summary

    def test_only_completed_failures_in_play_send_a_notice(self):
        self.report('a' * 20, {'status': 'retry', 'runtime': {
            'results': [{'id': 'spell-advancement', 'status': 'fail'}],
        }})
        self.report('b' * 20, {
            'status': 'complete',
            'cases': [{'id': 'zip/module', 'status': 'fail'}],
            'runtime': {'results': [
                {'id': 'cleric-pack-and-hook', 'status': 'blocked'},
                {'id': 'environment', 'status': 'fail'},
                {'id': 'cleanup', 'status': 'fail'},
            ]},
            'regressionChecks': {'negativeControl': {'result': {'id': 'wizard-pack-and-hook', 'status': 'fail'}}},
        })
        with patch.object(notify_qa, 'pages') as pages, patch.object(notify_qa, 'api') as api:
            self.assertEqual(notify_qa.notify(self.reports, self.repo, self.branch), 0)
            pages.assert_not_called()
            api.assert_not_called()

    def test_replay_reuses_closed_issue_and_links_in_both_directions(self):
        summary = self.report('c' * 20, {
            'status': 'complete',
            'runtime': {'results': [{'id': 'wizard-pack-and-hook', 'status': 'fail'}]},
            'patrol': {'results': [{'id': 'area-movement', 'status': 'fail'}]},
        })
        issues = []
        issue_url = f'https://github.com/{self.repo}/issues/5'

        def create(path, *, payload):
            self.assertEqual(path, f'repos/{self.repo}/issues')
            self.assertTrue(payload['title'].startswith('[Prueba] '))
            self.assertIn(f'/blob/{self.branch}/reports/{summary.name}', payload['body'])
            self.assertIn('/reports/foundry-14.371-dnd5e-6.1.2.md', payload['body'])
            self.assertIn('`wizard-pack-and-hook`', payload['body'])
            self.assertIn('`area-movement`', payload['body'])
            issue = {**payload, 'number': 5, 'html_url': issue_url, 'state': 'open'}
            issues.append(issue)
            return issue

        with patch.object(notify_qa, 'pages', return_value=issues), patch.object(notify_qa, 'api', side_effect=create) as api:
            self.assertEqual(notify_qa.notify(self.reports, self.repo, self.branch, test=True), 1)
            first = summary.read_text(encoding='utf-8')
            self.assertEqual(first.count(issue_url), 1)
            issues[0]['state'] = 'closed'
            self.assertEqual(notify_qa.notify(self.reports, self.repo, self.branch, test=True), 0)
            self.assertEqual(summary.read_text(encoding='utf-8'), first)
            api.assert_called_once()

    def evidence(self, module_version, cases, *, date='2026-12-09T14:00:00+00:00', foundry='14.371', loaded=True):
        return {
            'date': date,
            'status': 'complete',
            'request': {
                'foundry': foundry,
                'system': {'repo': 'foundryvtt/dnd5e', 'tag': 'release-6.1.2', 'sha': 'system-sha'},
                'modules': [{'repo': 'owner/translation', 'id': 'translation',
                             'version': module_version, 'sha': f'sha-{module_version}'}],
            },
            'assets': {'translation': {'loaded': loaded}},
            'runtime': {'results': [{'id': case, 'status': status} for case, status in cases]},
        }

    def test_recovery_requires_later_versions_and_explicit_passes(self):
        failed = self.evidence('1.14.3', [('wizard-pack-and-hook', 'fail'), ('area-movement', 'fail')])
        ids = {'wizard-pack-and-hook', 'area-movement'}
        passed = [('wizard-pack-and-hook', 'pass'), ('area-movement', 'pass')]
        later = '2026-12-09T15:00:00+00:00'
        for candidate in (
            self.evidence('1.14.3', passed, date=later),
            self.evidence('1.14.2', passed, date=later),
            self.evidence('1.14.4', passed, date=later, foundry='14.370'),
            self.evidence('1.14.4', passed[:1], date=later),
            self.evidence('1.14.4', [passed[0], ('area-movement', 'blocked')], date=later),
            self.evidence('1.14.4', passed, date=later, loaded=False),
            self.evidence('1.14.4', passed),
        ):
            self.assertFalse(notify_qa.verifies_recovery(failed, candidate, ids))
        recovered = self.evidence('1.14.4', passed + [('spell-advancement', 'fail')], date=later)
        self.assertTrue(notify_qa.verifies_recovery(failed, recovered, ids))
        self.assertTrue(notify_qa.later_combination(
            self.evidence('1.14.4-beta.2', [])['request'], self.evidence('1.14.4', [])['request'],
        ))

    def test_closes_existing_issue_once_and_restores_missing_recovery_link(self):
        failure = self.report('d' * 20, self.evidence('1.14.3', [('wizard-pack-and-hook', 'fail')]))
        recovery = self.report('e' * 20, self.evidence(
            '1.14.4', [('wizard-pack-and-hook', 'pass')], date='2026-12-09T15:00:00+00:00',
        ))
        issue = {
            'number': 5,
            'state': 'open',
            'html_url': f'https://github.com/{self.repo}/issues/5',
            'body': '<!-- foundry-qa-regression:qa%2Fsimulation:' + 'd' * 20 + ' -->\n\nInforme original.',
        }

        def update(path, *, method, payload):
            self.assertEqual(path, f'repos/{self.repo}/issues/5')
            self.assertEqual(method, 'PATCH')
            self.assertEqual(payload['state'], 'closed')
            self.assertEqual(payload['state_reason'], 'completed')
            self.assertIn('Informe original.', payload['body'])
            self.assertIn(f'/blob/{self.branch}/reports/{recovery.name}', payload['body'])
            issue.update(payload)
            return issue

        with patch.object(notify_qa, 'pages', return_value=[issue]), patch.object(notify_qa, 'api', side_effect=update) as api:
            self.assertEqual(notify_qa.notify(self.reports, self.repo, self.branch), 0)
            self.assertIn(issue['html_url'], failure.read_text(encoding='utf-8'))
            linked = recovery.read_text(encoding='utf-8')
            self.assertEqual(linked.count(issue['html_url']), 1)
            recovery.write_text('# QA\n\nResultados.\n', encoding='utf-8')
            self.assertEqual(notify_qa.notify(self.reports, self.repo, self.branch), 0)
            self.assertEqual(recovery.read_text(encoding='utf-8'), linked)
            api.assert_called_once()
