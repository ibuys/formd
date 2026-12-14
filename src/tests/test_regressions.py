"""
Regression tests for Formd's Markdown conversions (stdlib unittest).

Covers supported conversions and previously reported Markdown edge cases.
"""

from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.formd import ForMd  # noqa: E402


def convert(markdown, method):
    """Return text from a conversion (flip currently returns str or iterator)."""
    result = getattr(ForMd(markdown), method)()
    return result if isinstance(result, str) else "".join(result)


class TestSupportedMarkdown(unittest.TestCase):
    def test_two_inline_links_numbered_in_order(self):
        source = "Use [Python](https://python.org) or [Ruby](https://ruby-lang.org)."
        expected = ("Use [Python][1] or [Ruby][2].\n\n\n"
                    "[1]: https://python.org\n[2]: https://ruby-lang.org")
        self.assertEqual(convert(source, "ref_md"), expected)

    def test_multiple_link_round_trip(self):
        source = "[One](https://one.example) and [Two](https://two.example)."
        self.assertEqual(convert(convert(source, "ref_md"), "inline_md"), source)

    def test_named_numbered_collapsed_refs(self):
        samples = (
            "[Python][py]\n\n[py]: https://python.org",
            "[Python][42]\n\n[42]: https://python.org",
            "[Python][]\n\n[Python]: https://python.org",
        )
        for source in samples:
            with self.subTest(source=source):
                self.assertEqual(convert(source, "inline_md"), "[Python](https://python.org)")

    def test_multiple_named_refs(self):
        source = "[A][first] and [B][second]\n\n[first]: https://a.example\n[second]: https://b.example"
        expected = "[A](https://a.example) and [B](https://b.example)"
        self.assertEqual(convert(source, "inline_md"), expected)

    def test_mixed_inline_and_reference_links(self):
        source = "[A](https://a.example) and [B][b]\n\n[b]: https://b.example"
        self.assertEqual(convert(source, "inline_md"),
                         "[A](https://a.example) and [B](https://b.example)")

    def test_flip_selects_style_of_first_link(self):
        source = "[A][a] and [B](https://b.example)\n\n[a]: https://a.example"
        expected = "[A](https://a.example) and [B](https://b.example)"
        self.assertEqual(convert(source, "flip"), expected)

    def test_list_blockquote_heading_and_paragraphs(self):
        source = ("## Resources\n\n- [One](https://one.example)\n"
                  "> [Two](https://two.example)\n\nEnd of document.")
        referenced = convert(source, "ref_md")
        self.assertIn("- [One][1]\n> [Two][2]", referenced)
        self.assertEqual(convert(referenced, "inline_md"), source)

    def test_checklist_link_conversions(self):
        url = "https://thetaragroup.atlassian.net/browse/ITSUPPORT-7586"
        description = " Maintenance Checklist for November 1, 2026"
        for prefix in ("- ", "* ", "+ ", "1. ", "2) ", "  - ", "> - "):
            for marker in ("[ ]", "[x]", "[X]"):
                with self.subTest(prefix=prefix, marker=marker):
                    item = prefix + marker + " [ITSUPPORT-7586]"
                    source = item + "(" + url + ")" + description
                    referenced = item + "[1]" + description + "\n\n\n[1]: " + url
                    self.assertEqual(convert(source, "ref_md"), referenced)
                    self.assertEqual(convert(source, "flip"), referenced)
                    self.assertEqual(convert(referenced, "inline_md"), source)
                    self.assertEqual(convert(referenced, "flip"), source)

    def test_checklist_named_collapsed_and_shortcut_links(self):
        expected = "- [ ] [Site](https://example.com)"
        for link in ("[Site][site]", "[Site][]", "[Site]"):
            source = "- [ ] " + link + "\n\n[site]: https://example.com"
            with self.subTest(link=link):
                self.assertEqual(convert(source, "inline_md"), expected)

    def test_spaced_reference_link_outside_checklist(self):
        source = "See [x] [site].\n\n[site]: https://example.com"
        self.assertEqual(convert(source, "inline_md"),
                         "See [x](https://example.com).")

    def test_title_round_trip(self):
        source = '[Site](https://example.com "An informative title")'
        self.assertEqual(convert(convert(source, "ref_md"), "inline_md"), source)

    def test_angle_bracket_destination_round_trip(self):
        source = "[Site](<https://example.com/path with spaces>)"
        self.assertEqual(convert(convert(source, "ref_md"), "inline_md"), source)

    def test_url_one_pair_of_parentheses_round_trip(self):
        source = "[Article](https://en.wikipedia.org/wiki/Function_(mathematics))"
        referenced = ("[Article][1]\n\n\n"
                      "[1]: https://en.wikipedia.org/wiki/Function_(mathematics)")
        self.assertEqual(convert(source, "ref_md"), referenced)
        self.assertEqual(convert(referenced, "inline_md"), source)

    def test_url_query_fragment_percent_escape_round_trip(self):
        source = "[Query](https://example.com/search?q=a%20b&lang=en#results)"
        self.assertEqual(convert(convert(source, "ref_md"), "inline_md"), source)

    def test_unicode_link_text_round_trip(self):
        source = "Read [caf\u00e9 \u00e9tude](https://example.com/cafe)."
        self.assertEqual(convert(convert(source, "ref_md"), "inline_md"), source)

    def test_image_round_trip(self):
        source = "![A landscape](https://example.com/landscape.png)"
        self.assertEqual(convert(convert(source, "ref_md"), "inline_md"), source)

    def test_same_destination_two_labels_round_trip(self):
        source = "[First](https://example.com) and [Second](https://example.com)"
        self.assertEqual(convert(convert(source, "ref_md"), "inline_md"), source)

    def test_formatting_and_punctuation_in_link_text(self):
        source = "Try [*this*, please!](https://example.com)."
        self.assertEqual(convert(convert(source, "ref_md"), "inline_md"), source)

    def test_flip_leaves_linkless_document_unchanged(self):
        source = "# Introduction\n\nPlain text and a bare https://example.com URL.\n"
        self.assertEqual(convert(source, "flip"), source)

    def test_line_break_in_destination_is_normalized(self):
        source = "[Site](https:\n//example.com)"
        self.assertEqual(convert(source, "ref_md"), "[Site][1]\n\n\n[1]: https://example.com")

    def test_cli_ref_inline_and_default_flip(self):
        source = "[Site](https://example.com)"
        reference = "[Site][1]\n\n\n[1]: https://example.com"
        script = ROOT / "formd"
        cases = ((["-r"], source, reference),
                 (["-i"], reference, source),
                 ([], source, reference))
        for args, document, expected in cases:
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, str(script), *args],
                                        input=document, text=True,
                                        capture_output=True, check=True)
                self.assertEqual(result.stdout, expected)


class TestMarkdownEdgeCases(unittest.TestCase):

    """Valid Markdown that previously exposed conversion bugs."""

    def test_inline_code_span_is_not_rewritten(self):
        source = "Write `[Example](https://example.com)` literally."
        self.assertEqual(convert(source, "flip"), source)

    def test_fenced_code_block_is_not_rewritten(self):
        source = "```md\n[Example](https://example.com)\n```"
        self.assertEqual(convert(source, "flip"), source)

    def test_indented_code_block_is_not_rewritten(self):
        source = "    [Example](https://example.com)"
        self.assertEqual(convert(source, "flip"), source)

    def test_escaped_opening_bracket_is_not_a_link(self):
        source = r"Literal \[Example](https://example.com)"
        self.assertEqual(convert(source, "flip"), source)

    def test_escaped_link_does_not_consume_reference_number(self):
        source = r"Literal \[Not a link](https://wrong.example) and [Real](https://right.example)"
        expected = (r"Literal \[Not a link](https://wrong.example) and [Real][1]"
                    "\n\n\n[1]: https://right.example")
        self.assertEqual(convert(source, "ref_md"), expected)

    def test_reference_definition_at_start_of_file(self):
        for separator in ('\n', '\n\n', '\r\n\r\n'):
            source = "[site]: https://example.com" + separator + "[Site][site]"
            with self.subTest(separator=separator):
                self.assertEqual(convert(source, "inline_md"), "[Site](https://example.com)")

    def test_undefined_reference_is_left_unchanged(self):
        source = "See [Missing][not-defined]."
        for method in ('flip', 'inline_md', 'ref_md'):
            with self.subTest(method=method):
                self.assertEqual(convert(source, method), source)

    def test_undefined_reference_survives_conversion_of_real_link(self):
        source = '[Missing][unknown] and [Real][site]\n\n[site]: https://example.com'
        expected = '[Missing][unknown] and [Real](https://example.com)'
        self.assertEqual(convert(source, 'inline_md'), expected)

    def test_reference_label_matching_is_case_insensitive(self):
        source = "[Site][DOC]\n\n[doc]: https://example.com"
        self.assertEqual(convert(source, "inline_md"), "[Site](https://example.com)")

    def test_colon_is_valid_in_link_text(self):
        source = "[Note: important](https://example.com)"
        self.assertIn("[Note: important][1]", convert(source, "ref_md"))

    def test_caret_is_valid_in_link_text(self):
        source = "[Use ^ for exponentiation](https://example.com)"
        self.assertIn("[Use ^ for exponentiation][1]", convert(source, "ref_md"))

    def test_nested_brackets_in_link_text(self):
        source = "[A [nested] label](https://example.com)"
        self.assertIn("[A [nested] label][1]", convert(source, "ref_md"))

    def test_shortcut_reference_link_is_converted(self):
        source = "See [Python] for details.\n\n[Python]: https://python.org"
        self.assertEqual(convert(source, "inline_md"), "See [Python](https://python.org) for details.")

    def test_no_links_do_not_append_empty_reference_section(self):
        source = "# Notes\n\nNothing to convert."
        self.assertEqual(convert(source, "ref_md"), source)

    def test_leading_spaces_are_preserved_on_inline_conversion(self):
        source = "  [Site][ref]\n\n[ref]: https://example.com"
        self.assertEqual(convert(source, "inline_md"), "  [Site](https://example.com)")

    def test_reference_definitions_inside_fences_are_not_removed(self):
        source = "```md\n[name]: https://example.com\n```"
        self.assertEqual(convert(source, "inline_md"), source)

    def test_url_with_two_nested_pairs_of_parentheses(self):
        source = "[Article](https://example.com/a_(b_(c)))"
        expected = "[Article][1]\n\n\n[1]: https://example.com/a_(b_(c))"
        # Test the *intermediate* representation: a broken reference can
        # sometimes round-trip back to identical text by accident.
        self.assertEqual(convert(source, "ref_md"), expected)

    def test_closing_parenthesis_after_link_is_preserved(self):
        source = "Read [Site](https://example.com)) for details."
        expected = "Read [Site][1]) for details.\n\n\n[1]: https://example.com"
        self.assertEqual(convert(source, "ref_md"), expected)


if __name__ == "__main__":
    unittest.main()
