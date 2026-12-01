"""桌签预览的隐私边界、真实时效和手账历史保护。"""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from desk.fusion import morning, portable


class PortablePreviewTest(unittest.TestCase):
    def test_demo_never_reads_home_or_starts_external_process(self):
        with patch.object(portable.indexdb, 'config', return_value={'demo': True}), \
             patch.object(Path, 'home', side_effect=AssertionError('HOME scan')), \
             patch('subprocess.run', side_effect=AssertionError('external process')):
            self.assertEqual(len(portable.snapshot()['cards']), 2)
            self.assertFalse(portable.status('summary')['canRun'])
            self.assertIn('fileUrl', portable.status('summary'))
            self.assertFalse(portable.status('github')['canRun'])
            self.assertTrue(portable.artifact('sample-summary').is_file())
            self.assertEqual(len(portable.backfill()), 1)
            self.assertFalse(morning.schedule()['available'])

    def test_unconfigured_personal_mode_does_not_fall_back_to_demo(self):
        with tempfile.TemporaryDirectory() as temp, \
             patch.object(portable.indexdb, 'config', return_value={'demo': False}), \
             patch.object(portable, 'REGISTRY', Path(temp)/'missing.json'):
            self.assertFalse(portable.snapshot()['demo'])
            self.assertEqual(portable.snapshot()['cards'], [])
            self.assertTrue(portable.snapshot()['sourceStale'])
            self.assertEqual(portable.status()['state'], 'idle')

    def test_personal_snapshot_does_not_turn_old_source_green(self):
        source = {'inbox': {'checkedAt': 1, 'sourceBuiltAt': 1,
                           'cards': [{'id': 'test', 'title': 'old', 'canStamp': True}]}}
        with patch.object(portable, 'read_registry', return_value=(source, False)):
            result = portable.snapshot()
        self.assertEqual(result['checkedAt'], 1)
        self.assertTrue(result['sourceStale'])
        self.assertFalse(result['cards'][0]['canStamp'])

    def test_registered_summary_cannot_escape_export_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); exports = root/'exports'; exports.mkdir()
            (root/'secret.md').write_text('not an export')
            source = {'summaries': [{'id': 'test', 'date': '2026-01-01', 'file': '../secret.md'}]}
            with patch.object(portable, 'ROOT', root), patch.object(portable, 'EXPORTS', exports), \
                 patch.object(portable, 'read_registry', return_value=(source, False)):
                with self.assertRaises(ValueError): portable.artifact('test')
                (exports/'link.md').symlink_to(root/'secret.md')
                source['summaries'][0]['file'] = 'link.md'
                with self.assertRaises(ValueError): portable.artifact('test')
                (exports/'valid.md').write_text('# My own export')
                source['summaries'][0]['file'] = 'valid.md'
                self.assertEqual(portable.artifact('test'), (exports/'valid.md').resolve())

    def test_registry_symlink_is_not_followed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'other.json').write_text('{}')
            (root/'registry.json').symlink_to(root/'other.json')
            with patch.object(portable.indexdb, 'config', return_value={'demo':False}), \
                 patch.object(portable, 'REGISTRY', root/'registry.json'):
                with self.assertRaises(ValueError): portable.read_registry()

    def test_journal_dates_are_strict_and_no_future(self):
        with patch.object(morning, 'today_value', return_value='2026-12-01'):
            for value in ['2026-02-30', '../2026-12-01', '2026-12-02', '2026-1-1']:
                with self.assertRaises(ValueError): morning.journal_day(value)
            with self.assertRaises(ValueError): morning.journal_month('2027-01')

    def test_archive_deduplicates_and_never_rewrites_yesterday(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with patch.object(morning, 'ROOT', root), patch.object(morning, 'JOURNAL', root/'journal'), \
                 patch.object(morning, 'today_value', return_value='2026-12-01'):
                a=morning.save_journal({'date':'2026-12-01','readAt':1,'schedule':{'private':'none'},'today':[]})
                b=morning.save_journal({'date':'2026-12-01','readAt':2,'today':[]})
                self.assertEqual(a['frozenAt'], b['frozenAt'])
                self.assertNotIn('schedule', b['payload'])
                before=(root/'journal/2026-12-01.json').read_bytes()
                with patch.object(morning, 'today_value', return_value='2026-12-02'):
                    with self.assertRaises(ValueError): morning.save_journal({'date':'2026-12-01'})
                self.assertEqual(before,(root/'journal/2026-12-01.json').read_bytes())

    def test_snapshot_keeps_exact_yesterday_window(self):
        source={'demo':False,'board':{'today':[],'projects':[],'cards':[
            {'id':'y','title':'Yesterday','updatedAt':datetime.fromisoformat('2026-11-30T23:59:59+08:00').timestamp()*1000},
            {'id':'t','title':'Today','updatedAt':datetime.fromisoformat('2026-12-01T00:00:00+08:00').timestamp()*1000}]},'freshness':[]}
        mail={'cards':[],'checkedAt':1,'sourceBuiltAt':1,'sourceStale':True}
        with patch.object(morning.session_board,'snapshot',return_value=source), \
             patch.object(portable,'snapshot',return_value=mail), patch.object(portable,'status',return_value={'state':'idle'}):
            result=morning.snapshot(datetime.fromisoformat('2026-12-01T08:00:00+08:00'))
        self.assertEqual(result['yesterday']['count'],1)
        self.assertEqual(result['yesterday']['cards'][0]['id'],'y')
        self.assertTrue(result['freshness'][0]['stale'])

    def test_partial_refresh_preserves_other_successes(self):
        with patch.object(morning,'JOB',{'state':'running','steps':[{} for _ in range(3)]}), \
             patch.object(morning.bounded_sync,'run',return_value={'ok':False,'error':'offline'}), \
             patch.object(morning.bridge,'refresh',return_value={'ok':True}), \
             patch.object(portable,'refresh',return_value={'cards':[]}):
            morning._refresh()
            self.assertEqual(morning.JOB['state'],'partial')
            self.assertEqual([x['state'] for x in morning.JOB['steps']],['failed','done','done'])

    def test_default_homepage_does_not_load_pending_preview(self):
        root=Path(__file__).resolve().parents[1]
        self.assertNotIn('morning.js',(root/'app/index.html').read_text())
        preview=(root/'app/journal-preview.html').read_text()
        for asset in ['morning.js','github-study.js','summary.js','agent-status.js','star-nudge.js']:
            self.assertIn(asset,preview)
