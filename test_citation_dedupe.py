import unittest
from pathlib import Path
from conversation_ui import cited_hits

def hit(name):
    return dict(id=name, metadata=dict(name=name), text='原文 '+name)

class CitationDedupeTest(unittest.TestCase):
    def test_repeated_citations_show_each_source_once(self):
        turn = dict(citations=[1, 2, 1, 2, 3],
                    hits=[hit('不可信样本.md'), hit('服务规则.md'), hit('产品说明.md')])
        self.assertEqual([n for n, _ in cited_hits(turn)], [1, 2, 3])

    def test_toolbar_css_keeps_expand_sidebar_button(self):
        css = Path(__file__).with_name('theme.css').read_text(encoding='utf8')
        # The expand control lives inside stToolbar; hiding the whole toolbar
        # traps users with a collapsed sidebar.
        self.assertNotIn('[data-testid=stToolbar],', css)
        self.assertIn('[data-testid=stExpandSidebarButton]', css)

if __name__ == '__main__':
    unittest.main()
