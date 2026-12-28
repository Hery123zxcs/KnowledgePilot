import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import usage_limit

TZ = ZoneInfo('Asia/Shanghai')
# 2026-12-28 12:00 Asia/Shanghai
NOON = datetime(2026, 12, 28, 12, 0, tzinfo=TZ).timestamp()
NEXT_DAY = NOON + 86400

class UsageLimitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = usage_limit.LEDGER
        usage_limit.LEDGER = Path(self.tmp.name) / 'ledger.sqlite3'

    def tearDown(self):
        usage_limit.LEDGER = self.old
        self.tmp.cleanup()

    def test_daily_token_cap_blocks(self):
        with patch.dict(os.environ, {'DAILY_TOKEN_LIMIT': '1000', 'VISITOR_DAILY_LIMIT': '10'}):
            usage_limit.check('s1', NOON)
            usage_limit.record('s1', 999, NOON)
            usage_limit.check('s1', NOON)
            usage_limit.record('s2', 1, NOON)
            with self.assertRaises(usage_limit.UsageBlocked) as ctx:
                usage_limit.check('s3', NOON)
            self.assertIn('今日演示额度已用完', str(ctx.exception))

    def test_resets_next_day_shanghai(self):
        with patch.dict(os.environ, {'DAILY_TOKEN_LIMIT': '100', 'VISITOR_DAILY_LIMIT': '1'}):
            usage_limit.record('s1', 100, NOON)
            with self.assertRaises(usage_limit.UsageBlocked):
                usage_limit.check('s1', NOON)
            usage_limit.check('s1', NEXT_DAY)  # next Shanghai day: fresh quota
            used, limit, calls, vlimit = usage_limit.today_usage(NEXT_DAY, 's1')
            self.assertEqual((used, calls), (0, 0))

    def test_visitor_daily_limit(self):
        with patch.dict(os.environ, {'DAILY_TOKEN_LIMIT': '1000000', 'VISITOR_DAILY_LIMIT': '3'}):
            for _ in range(3):
                usage_limit.check('s1', NOON)
                usage_limit.record('s1', 10, NOON)
            with self.assertRaises(usage_limit.UsageBlocked) as ctx:
                usage_limit.check('s1', NOON)
            self.assertIn('提问次数已达上限', str(ctx.exception))
            usage_limit.check('other-visitor', NOON)  # other sessions unaffected
            usage_limit.check(None, NOON)  # developer path skips visitor cap

    def test_defaults(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(usage_limit.daily_token_limit(), 200000)
            self.assertEqual(usage_limit.visitor_daily_limit(), 10)

    def test_usage_total_and_estimate(self):
        self.assertEqual(usage_limit.usage_total({'total_tokens': 42}), 42)
        self.assertEqual(usage_limit.usage_total({'prompt_tokens': 10, 'completion_tokens': 5}), 15)
        self.assertIsNone(usage_limit.usage_total({}))
        self.assertIsNone(usage_limit.usage_total(None))
        self.assertEqual(usage_limit.estimate_tokens('你好', 'abc', None), 5)

if __name__ == '__main__':
    unittest.main()
