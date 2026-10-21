import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
      sys.path.insert(0, str(ROOT))
from src.formd import ForMd  # noqa: E402

class TestForMd(unittest.TestCase):
    no_md = ''
    ref = '[Markdown][1]\n\n\n[1]: http://en.wikipedia.com/wiki/Markdown'
    inl = '[Markdown](http://en.wikipedia.com/wiki/Markdown)'
    lref = '+ A: [Markdown][1]\n\n\n[1]: http://en.wikipedia.com/wiki/Markdown'
    linl = '+ A: [Markdown](http://en.wikipedia.com/wiki/Markdown)'
    space_ref = '[Markdown][1]\n\n\n [1]: http://en.wikipedia.com/wiki/Markdown'

    def test_none(self):
        f = ForMd(self.no_md)
        flip_conv = f.flip()
        f = ForMd(flip_conv)
        flip_conv = f.flip()
        self.assertEqual(self.no_md, flip_conv)

    def test_ref(self):
        f = ForMd(self.inl)
        ref_conv = next(iter(f.ref_md()))
        self.assertEqual(self.ref, ref_conv)

    def test_inl(self):
        f = ForMd(self.ref)
        inline_conv = next(iter(f.inline_md()))
        self.assertEqual(self.inl, inline_conv)

    def test_flip(self):
        f = ForMd(self.ref)
        inline_conv = next(iter(f.inline_md()))
        self.assertEqual(self.inl, inline_conv)

    def test_break_url(self):
        """Format URLs spanning across a line break"""
        cross_inl = self.inl.replace('http:', 'http:\n')
        cross_ref = self.ref.replace('http:', 'http:')
        f = ForMd(cross_inl)
        ref_conv = next(iter(f.ref_md()))
        self.assertEqual(cross_ref, ref_conv)

    def test_flip_lst_link(self):
        """Format links embedded in markdown lists"""
        f = ForMd(self.lref)
        inline_conv = next(iter(f.inline_md()))
        self.assertEqual(self.linl, inline_conv)

    def test_space_ref(self):
        """Format links embedded in markdown lists"""
        f = ForMd(self.space_ref)
        ref_conv = next(iter(f.ref_md()))
        self.assertEqual(self.ref, ref_conv)

if __name__ == '__main__':
    unittest.main()
