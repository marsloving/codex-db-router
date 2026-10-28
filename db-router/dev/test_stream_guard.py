import unittest
from stream_guard import StreamGuard,StreamGuardError
class GuardTests(unittest.TestCase):
    def test_whitespace_across_deltas(self):
        g=StreamGuard(max_whitespace=4)
        g.feed('t','i','{"rows":[[0]] ')
        with self.assertRaises(StreamGuardError):g.feed('t','i',' \n\t ')
    def test_string_whitespace_and_split_escape(self):
        g=StreamGuard(max_whitespace=4)
        g.feed('t','i','{"answer":"quoted\\')
        g.feed('t','i','"'+(' '*100)+'done"}')
    def test_utf8_budget_and_turn_isolation(self):
        g=StreamGuard(max_bytes=6)
        g.feed('a','i','中文');g.feed('b','i','中文')
        with self.assertRaises(StreamGuardError):g.feed('a','j','x')
    def test_progress_resets_and_item_isolation(self):
        g=StreamGuard(max_whitespace=4)
        g.feed('t','i','    ,    ');g.feed('t','j','    ')
if __name__=='__main__':unittest.main()
