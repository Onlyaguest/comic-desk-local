"""额度小标：没装 CodexBar 不显示；读到的只留额度不留账号；样例模式不调外部 CLI；一家读不到照实标。"""
import json, os, stat, sys, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib'))
from desk.fusion import quota

# 字段照 CodexBar 0.85.0 docs/cli.md 的 JSON 样例；Kimi 那行是空环境实跑的出错形状
REAL = [
    {'provider': 'codex', 'source': 'openai-web',
     'usage': {'primary': {'usedPercent': 28, 'windowMinutes': 300, 'resetsAt': '2099-12-04T19:15:00Z'},
               'secondary': {'usedPercent': 59, 'windowMinutes': 10080, 'resetsAt': '2099-12-05T17:00:00Z'},
               'tertiary': None, 'updatedAt': '2099-12-04T18:10:22Z',
               'identity': {'providerID': 'codex', 'accountEmail': 'someone@example.com', 'accountOrganization': 'Org X', 'loginMethod': 'plus'},
               'accountEmail': 'someone@example.com', 'accountOrganization': 'Org X', 'loginMethod': 'plus'},
     'credits': {'remaining': 112.4, 'updatedAt': '2099-12-04T18:10:21Z'},
     'openaiDashboard': {'signedInEmail': 'someone@example.com'}},
    {'provider': 'kimi', 'source': 'auto', 'error': {'code': 1, 'kind': 'provider', 'message': 'No available fetch strategy for kimi.'}},
]


def fake_cli(d, body, code=1, sleep=0):
    p = Path(d) / 'codexbar'
    p.write_text(f'#!/bin/sh\nsleep {sleep}\necho "$@" > "{d}/args"\ncat <<"EOF"\n{body}\nEOF\nexit {code}\n')
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


class ParseTests(unittest.TestCase):
    def test_keeps_quota_drops_account(self):
        items = quota.parse(json.dumps(REAL))
        self.assertEqual([x['name'] for x in items], ['Codex', 'Kimi'])
        codex = items[0]
        self.assertEqual([(w['label'], w['used'], w['left']) for w in codex['windows']], [('5 小时', 28, 72), ('本周', 59, 41)])
        self.assertEqual(codex['credits'], 112.4)
        text = json.dumps(items, ensure_ascii=False)
        for secret in ('someone@example.com', 'Org X', 'plus', 'signedInEmail'):
            self.assertNotIn(secret, text)

    def test_unreadable_provider_marked(self):
        kimi = quota.parse(json.dumps(REAL))[1]
        self.assertEqual(kimi['windows'], [])
        self.assertIn('No available fetch strategy', kimi['error'])

    def test_single_object_and_bad_input(self):
        self.assertEqual(len(quota.parse(json.dumps(REAL[0]))), 1)
        for bad in ('', 'not json', '42', None):
            self.assertIsNone(quota.parse(bad))
        odd = quota.parse(json.dumps([{'provider': 'x', 'usage': {'primary': {'usedPercent': 'lots'}, 'secondary': {'usedPercent': 140}}}]))[0]
        self.assertEqual([w['used'] for w in odd['windows']], [100])

    def test_labels(self):
        self.assertEqual(quota._window_label(1440, ''), '今天')
        self.assertEqual(quota._window_label(None, '会话'), '会话')
        self.assertEqual(quota._window_label(90, ''), '90 分钟')


class SummaryTests(unittest.TestCase):
    def setUp(self):
        quota._LAST.clear()

    def settings(self, demo, enabled=None, cmd=''):
        cfg = {'demo': demo}
        if enabled is not None:
            cfg['codexbarEnabled'] = enabled
        if cmd:
            cfg['codexbarCommand'] = cmd
        return patch('desk.indexdb.config', return_value=cfg)

    def test_not_installed_is_silent(self):
        with tempfile.TemporaryDirectory() as d, self.settings(False), patch.dict(os.environ, {'PATH': d}), \
                patch.object(quota, 'EXTRA_BIN', ()), patch.object(quota, 'APP_CLI', ()):
            self.assertEqual(quota.summary(), {'ok': True, 'installed': False, 'items': []})

    def test_sample_mode_never_runs_cli(self):
        with tempfile.TemporaryDirectory() as d:
            cli = fake_cli(d, json.dumps(REAL))
            with self.settings(True, cmd=cli), patch('subprocess.run', side_effect=AssertionError('样例模式不该调外部 CLI')):
                r = quota.summary()
            self.assertFalse(Path(d, 'args').exists())
        self.assertTrue(r['demo'] and r['installed'])
        self.assertEqual(r['note'], '样例数据，不对应真实账号')
        self.assertEqual(r['readable'], 2); self.assertEqual(r['unreadable'], 1)

    def test_sample_resets_shift_to_future(self):
        now = datetime(2030, 5, 1, tzinfo=timezone.utc)
        claude = [x for x in quota.sample(now) if x['id'] == 'claude'][0]
        self.assertEqual(claude['windows'][0]['resetsAt'], '2030-05-01T01:05:00Z')

    def test_personal_mode_reads_cli_even_on_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as d:
            cli = fake_cli(d, json.dumps(REAL), code=1)
            with self.settings(False, cmd=cli):
                r = quota.summary()
            self.assertEqual(Path(d, 'args').read_text().split(), ['usage', '--format', 'json', '--no-color'])
        self.assertFalse(r['demo']); self.assertEqual(r['source'], 'codexbar')
        self.assertEqual((r['readable'], r['unreadable']), (1, 1))
        self.assertNotIn('someone@example.com', json.dumps(r))

    def test_sample_mode_opt_in(self):
        with tempfile.TemporaryDirectory() as d:
            cli = fake_cli(d, json.dumps(REAL[:1]), code=0)
            with self.settings(True, enabled=True, cmd=cli):
                r = quota.summary()
        self.assertFalse(r['demo']); self.assertEqual(r['readable'], 1)

    def test_personal_mode_opt_out(self):
        with tempfile.TemporaryDirectory() as d:
            cli = fake_cli(d, json.dumps(REAL))
            with self.settings(False, enabled=False, cmd=cli):
                self.assertFalse(quota.summary()['installed'])
            self.assertFalse(Path(d, 'args').exists())

    def test_sample_mode_opt_out_hides_demo(self):
        with self.settings(True, enabled=False):
            self.assertEqual(quota.summary(), {'ok': True, 'installed': False, 'items': []})

    def test_garbage_and_timeout_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as d:
            with self.settings(False, cmd=fake_cli(d, 'Traceback: boom')):
                r = quota.summary()
            self.assertTrue(r['installed']); self.assertEqual(r['items'], []); self.assertIn('JSON', r['error'])
            quota._LAST.clear()
            with self.settings(False, cmd=fake_cli(d, '[]', sleep=3)), patch.object(quota, 'TIMEOUT', 1):
                r = quota.summary()
            self.assertIn('秒没回', r['error'])

    def test_back_to_back_reads_share_one_run(self):
        with tempfile.TemporaryDirectory() as d:
            cli = fake_cli(d, json.dumps(REAL))
            with self.settings(False, cmd=cli), patch.object(quota, 'run_cli', wraps=quota.run_cli) as run:
                quota.summary(); quota.summary()
            self.assertEqual(run.call_count, 1)

    def test_finds_app_bundled_cli(self):
        with tempfile.TemporaryDirectory() as d:
            cli = fake_cli(d, '[]')
            with patch.dict(os.environ, {'PATH': '/nonexistent'}), patch.object(quota, 'EXTRA_BIN', ()), patch.object(quota, 'APP_CLI', (cli,)):
                self.assertEqual(quota.find_cli(), cli)
            self.assertIsNone(quota.find_cli(str(Path(d) / 'missing')))


if __name__ == '__main__':
    unittest.main()
