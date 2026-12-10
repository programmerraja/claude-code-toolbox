import datetime as dt
import json
import os
import sqlite3
import tempfile
import unittest

import cursor_cost as cc

SINCE = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc).timestamp()
UNTIL = dt.datetime(2026, 12, 10, tzinfo=dt.timezone.utc).timestamp()
IN_MS = int(dt.datetime(2026, 12, 5, tzinfo=dt.timezone.utc).timestamp() * 1000)
OLD_MS = int(dt.datetime(2026, 10, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)


def iso(day, sec):
    return dt.datetime(2026, 12, day, 0, 0, sec, tzinfo=dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')


def tool_bubble(day, sec, name, params, result, status='completed', error=None):
    return {'type': 2, 'text': '', 'createdAt': iso(day, sec), 'tokenCount': {'inputTokens': 0, 'outputTokens': 0},
            'toolFormerData': {'name': name, 'params': json.dumps(params) if params is not None else None,
                               'rawArgs': '', 'result': result, 'status': status, 'error': error}}


class FakeStateDb:
    def __init__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, 'state.vscdb')
        self.con = sqlite3.connect(self.path)
        self.con.execute('CREATE TABLE cursorDiskKV (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB)')

    def put(self, key, value):
        self.con.execute('INSERT INTO cursorDiskKV VALUES (?, ?)', (key, json.dumps(value)))

    def close(self):
        self.con.commit()
        self.con.close()
        self.dir.cleanup()


class CursorCostTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeStateDb()
        cid = 'c1'
        self.db.put(f'composerData:{cid}', {
            'createdAt': IN_MS, 'lastUpdatedAt': IN_MS,
            'modelConfig': {'modelName': 'auto-smart'},
            'promptTokenBreakdown': {'categories': [{'id': 'system_prompt', 'estimatedTokens': 1000},
                                                    {'id': 'conversation', 'estimatedTokens': 5}]},
        })
        self.db.put(f'bubbleId:{cid}:u1', {'type': 1, 'text': 'look at the file', 'createdAt': iso(5, 0),
                                           'modelInfo': {'modelName': 'auto-smart'}})
        read = {'targetFile': 'x.py'}
        self.db.put(f'bubbleId:{cid}:a1', tool_bubble(5, 1, 'read_file_v2', read, '{"lines": 3}'))
        self.db.put(f'bubbleId:{cid}:a2', tool_bubble(5, 2, 'read_file_v2', read, '{"lines": 3}'))  # strict repeat
        self.db.put(f'bubbleId:{cid}:a3', tool_bubble(5, 3, 'edit_file_v2', {'relativeWorkspacePath': 'x.py'},
                                                     '{"afterContentId": "y"}'))
        self.db.put(f'bubbleId:{cid}:a4', tool_bubble(5, 4, 'read_file_v2', read, '{"lines": 3}'))  # loose only
        self.db.put(f'bubbleId:{cid}:a5', {'type': 2, 'text': 'Done.', 'createdAt': iso(5, 5),
                                           'tokenCount': {'inputTokens': 0, 'outputTokens': 0}})
        self.db.put(f'bubbleId:{cid}:a6', tool_bubble(5, 6, 'await', None, 'waited'))
        self.db.put(f'bubbleId:{cid}:a7', tool_bubble(5, 7, 'await', None, 'waited'))  # wait repeat, not headline

        # Missing results never count as repeats.
        cid2 = 'c2'
        self.db.put(f'composerData:{cid2}', {'createdAt': IN_MS, 'lastUpdatedAt': IN_MS,
                                             'modelConfig': {'modelName': 'claude-sonnet-4-6'}})
        self.db.put(f'bubbleId:{cid2}:u1', {'type': 1, 'text': 'hi', 'createdAt': iso(6, 0),
                                            'modelInfo': {'modelName': 'claude-sonnet-4-6'}})
        self.db.put(f'bubbleId:{cid2}:a1', tool_bubble(6, 1, 'ripgrep_raw_search', {'pattern': 'p'}, None))
        self.db.put(f'bubbleId:{cid2}:a2', tool_bubble(6, 2, 'ripgrep_raw_search', {'pattern': 'p'}, None))

        # A chat that ended before the window is ignored.
        cid3 = 'c3'
        self.db.put(f'composerData:{cid3}', {'createdAt': OLD_MS, 'lastUpdatedAt': OLD_MS})
        self.db.put(f'bubbleId:{cid3}:a1', tool_bubble(1, 0, 'read_file_v2', read, '{"lines": 3}'))
        self.db.con.commit()

        self.out = cc.analyze(self.db.path, SINCE, UNTIL, (3.0, 15.0), sample_n=4)

    def tearDown(self):
        self.db.close()

    def test_old_chat_is_excluded(self):
        self.assertEqual(self.out['chats_in_window'], 2)

    def test_strict_repeat_counted_once(self):
        self.assertEqual(self.out['repeats_headline']['calls'], 1)

    def test_edit_breaks_repeat_but_loose_bound_keeps_it(self):
        self.assertEqual(self.out['upper_bound_any_identical_in_window']['calls'], 2)

    def test_waits_reported_apart(self):
        self.assertEqual(self.out['waiting_repeats_not_in_headline']['calls'], 1)
        self.assertEqual(self.out['repeats_headline']['by_category'].get('waiting'), None)

    def test_missing_results_are_not_repeats(self):
        self.assertEqual(self.out['tool_results_missing'], 2)
        # Any-type repeats ignore results: read a2, read a4, await a7, and the second ripgrep.
        self.assertEqual(self.out['any_type_repeats_within_20_calls']['calls'], 4)
        self.assertEqual(self.out['repeats_headline']['calls'], 1)

    def test_auto_model_uses_auto_price_and_claude_uses_list_price(self):
        models = self.out['by_model']
        self.assertFalse(models['auto-smart']['priced_from_list'])
        self.assertTrue(models['claude-sonnet-4-6']['priced_from_list'])

    def test_cost_split_adds_up(self):
        split = self.out['cost_split_usd']
        self.assertAlmostEqual(sum(split.values()), self.out['cost_usd_est'], delta=0.02)

    def test_tool_names_mapped_to_cost_py_categories(self):
        self.assertIn('file read', self.out['tool_calls'])
        self.assertIn('search', self.out['tool_calls'])

    def test_no_prompt_text_or_paths_in_output(self):
        text = json.dumps(self.out)
        self.assertNotIn('look at the file', text)
        self.assertNotIn('x.py', text)

    def test_sample_is_redacted(self):
        self.assertTrue(self.out['sample'])
        for s in self.out['sample']:
            self.assertNotIn('x.py', s['shape'])

    def test_receipt_never_overwrites(self):
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            try:
                cc.save_receipt_image(self.out)
                cc.save_receipt_image(self.out)
                files = sorted(f for f in os.listdir(d) if f.endswith('.svg'))
            finally:
                os.chdir(cwd)
        self.assertEqual(len(files), 2)
        self.assertTrue(all(f.startswith('cursortask-receipt-') for f in files))


if __name__ == '__main__':
    unittest.main()
