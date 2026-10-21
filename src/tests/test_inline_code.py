"""Regression tests for CommonMark-style backtick code spans.

Only fenced code and code spans are protected; this is not a complete
CommonMark parser (HTML, nested containers, and inline-code link labels remain
separate problems).
"""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.formd import ForMd  # noqa: E402


def convert(source, method):
    """Consume Formd's generator or return the flip result."""
    result = getattr(ForMd(source), method)()
    return result if isinstance(result, str) else ''.join(result)


class TestInlineCodeSpans(unittest.TestCase):
    def test_link_label_with_two_code_spans_is_converted(self):
        source = '[use `git` and `vim`](https://example.com)'
        reference = '[use `git` and `vim`][1]\n\n\n[1]: https://example.com'
        self.assertEqual(convert(source, 'ref_md'), reference)
        self.assertEqual(convert(reference, 'inline_md'), source)

    def test_code_span_link_label_survives_around_protected_code(self):
        source = ('`[Hidden](https://hidden.example)` and '
                  '[read `README.md`](https://example.com)')
        expected = ('`[Hidden](https://hidden.example)` and '
                    '[read `README.md`][1]\n\n\n[1]: https://example.com')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_link_partially_inside_code_is_not_replaced(self):
        source = '[not `a link](https://ignored.example)` and [Real](https://real.example)'
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_crlf_blank_line_does_not_create_code_span(self):
        source = '`first\r\n\r\n[Real](https://real.example) and `'
        expected = '`first\r\n\r\n[Real][1] and `\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_only_code_is_untouched_in_all_modes(self):
        source = '`[Example](https://example.com)`'
        for method in ('flip', 'ref_md', 'inline_md'):
            with self.subTest(method=method):
                self.assertEqual(convert(source, method), source)

    def test_multiple_code_spans_and_one_link(self):
        source = ('`[One](https://one.example)` and '
                  '[Real](https://real.example) and '
                  '`[Two](https://two.example)`')
        expected = (source.replace('[Real](https://real.example)', '[Real][1]')
                    + '\n\n\n[1]: https://real.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_first_link_inside_code_does_not_choose_flip_direction(self):
        source = ('`[Code](https://ignored.example)` and [Real][site]\n\n'
                  '[site]: https://real.example')
        self.assertEqual(convert(source, 'flip'),
                         '`[Code](https://ignored.example)` and [Real](https://real.example)')

    def test_double_backticks_protect_single_backtick_content(self):
        source = '`` `[Code](https://ignored.example)` `` and [Real](https://real.example)'
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_triple_backticks_midline_are_code_span_not_fence(self):
        source = 'Example ``` [Code](https://ignored.example) ``` [Real](https://real.example)'
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_unequal_backtick_runs_do_not_close_span(self):
        source = '``[Real](https://real.example)`'
        expected = '``[Real][1]`\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_unmatched_backtick_is_literal(self):
        source = '`not code [Real](https://real.example)'
        expected = '`not code [Real][1]\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_code_span_can_cross_one_line_ending(self):
        source = ('`[Code](https://ignored.example)\n'
                  'is code` and [Real](https://real.example)')
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_code_span_does_not_cross_blank_line(self):
        source = '`unmatched\n\n[Real](https://real.example) then `'
        expected = '`unmatched\n\n[Real][1] then `\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_escaped_backtick_does_not_open_span(self):
        source = r'\`not code [Real](https://real.example) `'
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_two_backslashes_do_not_escape_opener(self):
        source = r'\\`[Code](https://ignored.example)` [Real](https://real.example)'
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_backslashes_inside_code_do_not_escape_closer(self):
        source = '`[Code](https://ignored.example)\\` [Real](https://real.example)'
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_inline_code_reference_is_not_removed_or_used(self):
        source = ('`[site]: https://wrong.example`\n\n'
                  '[Real][site]\n\n[site]: https://right.example')
        expected = '`[site]: https://wrong.example`\n\n[Real](https://right.example)'
        self.assertEqual(convert(source, 'inline_md'), expected)

    def test_reference_link_in_code_does_not_consume_number(self):
        source = ('`[Hidden][site]` [Real][site]\n\n'
                  '[site]: https://real.example')
        self.assertEqual(convert(source, 'ref_md'),
                         '`[Hidden][site]` [Real][1]\n\n\n[1]: https://real.example')

    def test_multiple_links_ignore_code_for_numbering(self):
        source = ('[One](https://one.example) '
                  '`[Skip](https://skip.example)` '
                  '[Two](https://two.example)')
        expected = ('[One][1] `[Skip](https://skip.example)` [Two][2]'
                    '\n\n\n[1]: https://one.example\n[2]: https://two.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_fenced_blocks_and_inline_code_combine(self):
        source = ('```md\n[Hidden](https://fence.example)\n```\n\n'
                  '`[Hidden](https://code.example)` and [Real](https://real.example)')
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_crlf_inline_span_retained_verbatim(self):
        source = ('`[Hidden](https://ignored.example)\r\n'
                  'here` and [Real](https://real.example)')
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_code_after_reference_link_preserved_on_inline_conversion(self):
        source = ('[Real][site] and `[Hidden](https://hidden.example)`\n\n'
                  '[site]: https://real.example')
        expected = '[Real](https://real.example) and `[Hidden](https://hidden.example)`'
        self.assertEqual(convert(source, 'inline_md'), expected)

    def test_inline_code_within_link_label_should_be_convertible(self):
        # A code span entirely inside a valid link label must not block it.
        source = 'Read [the `manual`](https://example.com).'
        expected = 'Read [the `manual`][1].\n\n\n[1]: https://example.com'
        self.assertEqual(convert(source, 'ref_md'), expected)


if __name__ == '__main__':
    unittest.main()
