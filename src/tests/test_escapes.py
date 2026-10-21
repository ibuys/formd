"""Regression tests for Markdown backslash escapes in link syntax.

A backslash escapes punctuation only if it is not itself escaped. A converter
must not rewrite literal link-looking examples or count them as real links.
"""

from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.formd import ForMd  # noqa: E402


def convert(source, method):
    """Apply a ForMd conversion with its established string/generator API."""
    result = getattr(ForMd(source), method)()
    return result if isinstance(result, str) else ''.join(result)


class TestEscapedLinkSyntax(unittest.TestCase):
    def test_escaped_opening_bracket_is_not_a_link_in_any_mode(self):
        source = r'Type \[Example](https://example.com) literally.'
        for method in ('flip', 'ref_md', 'inline_md'):
            with self.subTest(method=method):
                self.assertEqual(convert(source, method), source)

    def test_odd_backslashes_escape_opening_bracket(self):
        for count in (1, 3, 5):
            source = 'Use ' + '\\' * count + '[Literal](https://example.com)'
            with self.subTest(count=count):
                self.assertEqual(convert(source, 'ref_md'), source)
                self.assertEqual(convert(source, 'flip'), source)

    def test_even_backslashes_leave_opening_bracket_active(self):
        for count in (0, 2, 4):
            prefix = 'Use ' + '\\' * count
            source = prefix + '[Real](https://example.com)'
            expected = prefix + '[Real][1]\n\n\n[1]: https://example.com'
            with self.subTest(count=count):
                self.assertEqual(convert(source, 'ref_md'), expected)
                self.assertEqual(convert(expected, 'inline_md'), source)

    def test_escaped_link_does_not_take_a_reference_number(self):
        source = (r'Literal \[Not a link](https://wrong.example)'
                  ' and [Real](https://real.example)')
        expected = (r'Literal \[Not a link](https://wrong.example)'
                    ' and [Real][1]\n\n\n[1]: https://real.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_escaped_first_link_does_not_decide_flip_direction(self):
        source = (r'Literal \[Fake](https://wrong.example)'
                  ' and [Real][site]\n\n[site]: https://real.example')
        expected = (r'Literal \[Fake](https://wrong.example)'
                    ' and [Real](https://real.example)')
        self.assertEqual(convert(source, 'flip'), expected)

    def test_escaped_final_closing_bracket_is_not_valid_link(self):
        source = r'[Not a link\](https://wrong.example) and [Real](https://real.example)'
        expected = (r'[Not a link\](https://wrong.example) and [Real][1]'
                    '\n\n\n[1]: https://real.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_escaped_closing_parenthesis_cannot_end_inline_link(self):
        source = r'[Not a link](https://wrong.example\) and [Real](https://real.example)'
        expected = (r'[Not a link](https://wrong.example\) and [Real][1]'
                    '\n\n\n[1]: https://real.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_escaped_closing_parenthesis_in_url_before_real_closer(self):
        source = r'[Real](https://example.com/a\))'
        reference = r'[Real][1]' + '\n\n\n' + r'[1]: https://example.com/a\)'
        self.assertEqual(convert(source, 'ref_md'), reference)
        self.assertEqual(convert(reference, 'inline_md'), source)

    def test_escaped_closing_bracket_inside_label_is_literal(self):
        source = r'[Read this \] now](https://example.com)'
        reference = r'[Read this \] now][1]' + '\n\n\n[1]: https://example.com'
        self.assertEqual(convert(source, 'ref_md'), reference)
        self.assertEqual(convert(reference, 'inline_md'), source)

    def test_escaped_square_brackets_inside_label_are_literal(self):
        source = r'[See \[draft\] notes](https://example.com)'
        reference = r'[See \[draft\] notes][1]' + '\n\n\n[1]: https://example.com'
        self.assertEqual(convert(source, 'ref_md'), reference)
        self.assertEqual(convert(reference, 'inline_md'), source)

    def test_even_backslashes_before_closing_bracket_still_close_label(self):
        source = r'[A\\](https://example.com)'
        reference = r'[A\\][1]' + '\n\n\n[1]: https://example.com'
        self.assertEqual(convert(source, 'ref_md'), reference)
        self.assertEqual(convert(reference, 'inline_md'), source)

    def test_escaped_bracket_in_reference_identifier(self):
        source = r'[Read][the\]site]' + '\n\n' + r'[the\]site]: https://example.com'
        expected = '[Read](https://example.com)'
        self.assertEqual(convert(source, 'inline_md'), expected)

    def test_escaped_reference_definition_is_preserved(self):
        source = (r'\[fake]: https://fake.example' + '\n\n'
                  '[Real][site]\n\n[site]: https://real.example')
        expected = (r'\[fake]: https://fake.example' + '\n\n'
                    '[Real](https://real.example)')
        self.assertEqual(convert(source, 'inline_md'), expected)

    def test_escaped_reference_definition_does_not_pollute_ref_list(self):
        source = (r'\[fake]: https://fake.example' + '\n\n'
                  '[Real](https://real.example)')
        expected = (r'\[fake]: https://fake.example' + '\n\n'
                    '[Real][1]\n\n\n[1]: https://real.example')
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_two_backslashes_before_definition_do_not_make_it_valid(self):
        source = (r'\\[fake]: https://fake.example' + '\n\n'
                  '[Real][site]\n\n[site]: https://real.example')
        expected = (r'\\[fake]: https://fake.example' + '\n\n'
                    '[Real](https://real.example)')
        self.assertEqual(convert(source, 'inline_md'), expected)

    def test_escaped_definition_with_one_space_is_untouched(self):
        source = ('[Real][site]\n\n \\[fake]: https://fake.example\n'
                  '[site]: https://real.example')
        result = convert(source, 'inline_md')
        self.assertIn(' \\[fake]: https://fake.example', result)
        self.assertIn('[Real](https://real.example)', result)

    def test_mixed_escaped_and_real_round_trip(self):
        source = (r'Example: \[Fake](https://wrong.example) and '
                  r'[Read \[draft\]](https://real.example).')
        self.assertEqual(convert(convert(source, 'ref_md'), 'inline_md'), source)

    def test_image_introducer_escaped_still_leaves_real_link(self):
        # Escaping ! turns this into an ordinary link, not an image.
        source = r'\![Image label](https://example.com/img.png)'
        reference = r'\![Image label][1]' + '\n\n\n[1]: https://example.com/img.png'
        self.assertEqual(convert(source, 'ref_md'), reference)

    def test_escaped_link_in_inline_code_remains_untouched(self):
        source = ('`' + r'\[Fake](https://example.com)' + '` and '
                  '[Real](https://real.example)')
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)

    def test_escaped_link_in_fenced_code_remains_untouched(self):
        source = ('```markdown\n' + r'\[Fake](https://fake.example)'
                  + '\n```\n\n[Real](https://real.example)')
        expected = source.replace('[Real](https://real.example)', '[Real][1]')
        expected += '\n\n\n[1]: https://real.example'
        self.assertEqual(convert(source, 'ref_md'), expected)


    def test_cli_ref_mode_respects_escaped_links(self):
        source = (r'Literal \[Fake](https://fake.example) and '
                  '[Real](https://real.example)')
        expected = (r'Literal \[Fake](https://fake.example) and '
                    '[Real][1]\n\n\n[1]: https://real.example')
        result = subprocess.run([sys.executable, str(ROOT / 'formd'), '-r'],
                                input=source, text=True, capture_output=True,
                                check=True)
        self.assertEqual(result.stdout, expected)

    def test_reference_label_with_escaped_closing_bracket(self):
        source = r'[Real][ref\]]' + '\n\n' + r'[ref\]]: https://real.example'
        self.assertEqual(convert(source, 'inline_md'),
                         '[Real](https://real.example)')


if __name__ == '__main__':
    unittest.main()
