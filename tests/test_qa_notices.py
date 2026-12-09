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
