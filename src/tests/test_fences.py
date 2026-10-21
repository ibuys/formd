"""Protect fenced code blocks when converting Markdown links.

These tests exercise backtick and tilde fences, including blockquotes.
"""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.formd import ForMd  # noqa: E402


def convert(source, method):
    """Call a conversion method and consume its iterator if necessary."""
    result = getattr(ForMd(source), method)()
    return result if isinstance(result, str) else ''.join(result)


class TestFencedCode(unittest.TestCase):
    def test_only_fenced_code_preserved_by_all_conversion_modes(self):
        source = ('```markdown\n'
                  '[Example](https://example.com)\n'
                  '[example]: https://example.com\n'
                  '```\n')
        for method in ('flip', 'ref_md', 'inline_md'):
            with self.subTest(method=method):
                self.assertEqual(convert(source, method), source)

    def test_fence_without_closing_delimiter_protects_through_eof(self):
        source = '~~~md\n[Example](https://example.com)\n'
        for method in ('flip', 'ref_md', 'inline_md'):
            with self.subTest(method=method):
                self.assertEqual(convert(source, method), source)

    def test_inline_link_ignores_fenced_link_and_numbers_from_one(self):
        source = ('```markdown\n[Not a link](https://ignored.example)\n```\n\n'
                  'Visit [Actual](https://actual.example).')
        expected = ('```markdown\n[Not a link](https://ignored.example)\n```\n\n'
                    'Visit [Actual][1].\n\n\n[1]: https://actual.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_tilde_fence_is_protected(self):
        source = ('~~~python\n[Not a link](https://ignored.example)\n~~~\n\n'
                  'Visit [Actual](https://actual.example).')
        expected = ('~~~python\n[Not a link](https://ignored.example)\n~~~\n\n'
                    'Visit [Actual][1].\n\n\n[1]: https://actual.example')
        self.assertEqual(convert(source, 'flip'), expected)

    def test_inline_conversion_does_not_remove_fenced_reference_definition(self):
        source = ('```md\n[name]: https://wrong.example\n```\n\n'
                  '[Real][name]\n\n[name]: https://right.example')
        expected = ('```md\n[name]: https://wrong.example\n```\n\n'
                    '[Real](https://right.example)')
        self.assertEqual(convert(source, 'inline_md'), expected)

    def test_fenced_first_link_does_not_control_flip_direction(self):
        source = ('```md\n[Fenced](https://fenced.example)\n```\n\n'
                  '[Real][site]\n\n[site]: https://real.example')
        expected = ('```md\n[Fenced](https://fenced.example)\n```\n\n'
                    '[Real](https://real.example)')
        self.assertEqual(convert(source, 'flip'), expected)

    def test_fence_three_indenting_spaces_is_protected(self):
        source = ('   ```md\n'
                  '   [Fenced](https://fenced.example)\n'
                  '   ```\n\n'
                  '[Real](https://real.example)')
        expected = ('   ```md\n'
                    '   [Fenced](https://fenced.example)\n'
                    '   ```\n\n'
                    '[Real][1]\n\n\n[1]: https://real.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_shorter_closing_backticks_do_not_close_longer_fence(self):
        source = ('````md\n'
                  '[Fenced](https://one.example)\n'
                  '```\n'
                  '[Still fenced](https://two.example)\n'
                  '````\n\n'
                  '[Real](https://real.example)')
        expected = ('````md\n'
                    '[Fenced](https://one.example)\n'
                    '```\n'
                    '[Still fenced](https://two.example)\n'
                    '````\n\n'
                    '[Real][1]\n\n\n[1]: https://real.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_different_fence_character_cannot_close_block(self):
        source = ('~~~md\n'
                  '[Fenced](https://one.example)\n'
                  '```\n'
                  '[Still fenced](https://two.example)\n'
                  '~~~\n\n'
                  '[Real](https://real.example)')
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_closing_fence_cannot_have_trailing_text(self):
        source = ('```md\n'
                  '[Fenced](https://one.example)\n'
                  '``` not a closing fence\n'
                  '[Still fenced](https://two.example)\n'
                  '```\n\n'
                  '[Real](https://real.example)')
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_fences_protect_reference_definitions_in_both_directions(self):
        source = ('~~~\n[inside]: https://inside.example\n~~~\n\n'
                  '[Outside](https://outside.example)')
        expected = ('~~~\n[inside]: https://inside.example\n~~~\n\n'
                    '[Outside][1]\n\n\n[1]: https://outside.example')
        self.assertEqual(convert(source, 'ref_md'), expected)
        self.assertEqual(convert(expected, 'inline_md'), source)

    def test_multiple_fences_do_not_consume_reference_numbers(self):
        source = ('[One](https://one.example)\n\n'
                  '```\n[Hidden](https://hidden.example)\n```\n\n'
                  '[Two](https://two.example)\n\n'
                  '~~~\n[Hidden 2](https://hidden2.example)\n~~~')
        expected = ('[One][1]\n\n'
                    '```\n[Hidden](https://hidden.example)\n```\n\n'
                    '[Two][2]\n\n'
                    '~~~\n[Hidden 2](https://hidden2.example)\n~~~'
                    '\n\n\n[1]: https://one.example\n[2]: https://two.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_crlf_with_fenced_code_is_untouched(self):
        fence = '```md\r\n[Fenced](https://hidden.example)\r\n```'
        source = fence + '\r\n\r\n[Real](https://real.example)'
        result = convert(source, 'ref_md')
        self.assertIn(fence, result)
        self.assertIn('[Real][1]', result)
        self.assertNotIn('[2]:', result)

    def test_unclosed_fence_after_real_link_needs_references_before_fence(self):
        # Appending [1]: at the end of an unclosed fence makes it code, not a
        # reference definition. The text conversion must avoid that placement.
        source = '[Real](https://real.example)\n\n```md\n[Hidden](https://hidden.example)'
        result = convert(source, 'ref_md')
        self.assertLess(result.index('[1]: https://real.example'), result.index('```md'))
        self.assertEqual(convert(result, 'inline_md'), source)

    def test_fence_inside_blockquote_is_protected(self):
        source = ('> ~~~md\n> [Fenced](https://hidden.example)\n> ~~~\n\n'
                  '[Real](https://real.example)')
        self.assertIn('> [Fenced](https://hidden.example)', convert(source, 'ref_md'))

    def test_quoted_fence_delimiter_cannot_close_top_level_fence(self):
        source = '```md\n> ```\n[Hidden](https://hidden.example)\n```'
        self.assertEqual(convert(source, 'flip'), source)

    def test_unclosed_quoted_fence_ends_with_blockquote(self):
        source = '> ~~~md\n> [Hidden](https://hidden.example)\n\n[Real](https://real.example)'
        reference = convert(source, 'ref_md')
        self.assertIn('> [Hidden](https://hidden.example)', reference)
        self.assertIn('[Real][1]', reference)
        self.assertEqual(convert(reference, 'inline_md'), source)


if __name__ == '__main__':
    unittest.main()
