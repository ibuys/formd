#!/usr/bin/env python
"""
Seth Brown
02-24-12

Jonathan Buys
Updated: 2026-10-21
"""
from sys import stdin, stdout
import argparse
import re
from collections import OrderedDict
__version__ = '1.0.0'
__all__ = ['ForMd']


class ForMd:

    """Format Markdown text"""

    def __init__(self, text):
        super().__init__()
        self.text = text
        self.match_links = re.compile(r"""(\[(?:\\.|[^^\[\]:])*?\])\s?? # text
                                      (\[(?:\\.|[^\[\]:])*?\]|  # ref
                                      \(.*?\r?\n?.*?\)\)?)      # url
                                      """, re.VERBOSE)
        self.match_refs = re.compile(r'(?<=\n)\s?.*\[[^^\r?\n]*?\]:\s?.*')
        self.data = []

    @staticmethod
    def _fenced_spans(text):
        """Find fenced code blocks, including their opening/closing lines.

        Support CommonMark's top-level backtick and tilde fences (up to three
        leading spaces). An unclosed fence protects everything through EOF.
        """
        spans = []
        opener = None
        offset = 0
        for line in text.splitlines(keepends=True):
            content = line.rstrip('\r\n')
            if opener is None:
                match = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', content)
                if match:
                    delimiter, info = match.groups()
                    # A backtick fence cannot have backticks in its info string.
                    if delimiter[0] != '`' or '`' not in info:
                        opener = (delimiter[0], len(delimiter), offset)
            else:
                match = re.match(r'^ {0,3}(`{3,}|~{3,})[ \t]*$', content)
                if match:
                    delimiter = match.group(1)
                    if delimiter[0] == opener[0] and len(delimiter) >= opener[1]:
                        spans.append((opener[2], offset + len(line)))
                        opener = None
            offset += len(line)
        if opener is not None:
            spans.append((opener[2], len(text)))
        return spans

    @staticmethod
    def _code_spans_in_paragraph(text, offset):
        """Find code spans using equal-length backtick delimiter runs.

        An escaped run cannot open a code span, but backslashes inside a
        code span are literal, so even a preceded run can close the span.
        """
        runs = list(re.finditer(r'`+', text))
        next_by_length = {}
        closers = [None] * len(runs)
        for index in range(len(runs) - 1, -1, -1):
            length = len(runs[index].group())
            closers[index] = next_by_length.get(length)
            next_by_length[length] = index

        spans = []
        index = 0
        while index < len(runs):
            opener = runs[index]
            before = opener.start() - 1
            escaped = 0
            while before >= 0 and text[before] == '\\':
                escaped += 1
                before -= 1
            closing = closers[index]
            if escaped % 2 == 0 and closing is not None:
                spans.append((offset + opener.start(),
                              offset + runs[closing].end()))
                index = closing + 1
            else:
                index += 1
        return spans

    @classmethod
    def _protected_spans(cls, text):
        """Find fenced blocks and inline code spans as document offsets.

        Do not search for inline code inside fenced blocks, and never let an
        inline code span cross a blank-line paragraph boundary.
        """
        fences = cls._fenced_spans(text)
        spans = list(fences)
        cursor = 0
        for start, end in [*fences, (len(text), len(text))]:
            if start > cursor:
                segment = text[cursor:start]
                paragraph_start = 0
                blanks = re.finditer(r'(?:\r\n|(?<!\r)\n|\r(?!\n))[ \t]*'
                                         r'(?:\r\n|(?<!\r)\n|\r(?!\n))', segment)
                for blank in blanks:
                    spans.extend(cls._code_spans_in_paragraph(
                        segment[paragraph_start:blank.start()],
                        cursor + paragraph_start))
                    paragraph_start = blank.end()
                spans.extend(cls._code_spans_in_paragraph(
                    segment[paragraph_start:], cursor + paragraph_start))
            cursor = end
        return sorted(spans)

    @staticmethod
    def _is_escaped(text, position):
        """True if an odd number of backslashes precedes this character.

        Odd backslash runs escape the following punctuation, whereas even
        runs leave it active. Code spans are protected separately.
        """
        backslashes = 0
        position -= 1
        while position >= 0 and text[position] == "\\":
            backslashes += 1
            position -= 1
        return backslashes % 2 == 1

    @classmethod
    def _valid_link_match(cls, match, text):
        """Reject links with escaped opening or closing syntax delimiters."""
        for position in (match.start(1), match.end(1) - 1,
                         match.start(2), match.end(2) - 1):
            if cls._is_escaped(text, position):
                return False
        return True

    @staticmethod
    def _valid_reference_match(match, _text):
        """Require an actual definition opener, not a backslash and label.

        The historical reference matcher accepts arbitrary content before
        '[label]:'; definitions preceded by a backslash are prose, not defs.
        """
        candidate = match.group().lstrip()
        return candidate.startswith('[')

    @classmethod
    def _unprotected_matches(cls, pattern, text, allow_contained=False,
                             validator=None):
        """Ignore matches crossing protected code; optionally allow code in labels.

        Link labels can legitimately contain inline code (e.g. [the `manual`]).
        A match entirely inside code, or one crossing a code boundary, is never
        safe to replace; a match enclosing a complete code span can be valid.
        """
        spans = cls._protected_spans(text)
        span_idx = 0
        for match in pattern.finditer(text):
            if validator is not None and not validator(match, text):
                continue
            while span_idx < len(spans) and spans[span_idx][1] <= match.start():
                span_idx += 1
            index = span_idx
            while index < len(spans) and spans[index][0] < match.end():
                start, end = spans[index]
                if end > match.start() and not (
                        allow_contained and match.start() < start
                        and end < match.end()):
                    break
                index += 1
            else:
                yield match

    @classmethod
    def _sub_unprotected(cls, pattern, text, replacement, allow_contained=False,
                         validator=None):
        """Replace safe matches, preserving protected code verbatim."""
        pieces = []
        cursor = 0
        for match in cls._unprotected_matches(pattern, text, allow_contained,
                                              validator):
            pieces.append(text[cursor:match.start()])
            pieces.append(replacement(match))
            cursor = match.end()
        pieces.append(text[cursor:])
        return ''.join(pieces)

    def _links(self):
        """Find Markdown links outside code spans and fences."""
        for match in self._unprotected_matches(
                self.match_links, self.text, allow_contained=True,
                validator=self._valid_link_match):
            text, ref = match.groups()
            yield text, ref.replace('\n', '').replace('\r', '')

    def _refs(self):
        """Find Markdown references outside code spans and fences."""
        refs = (match.group(0) for match in
                self._unprotected_matches(self.match_refs, self.text,
                                          validator=self._valid_reference_match))
        refs = sorted([_.lstrip().replace('\n', '').replace('\r', '')
                for _ in refs])
        return OrderedDict(i.split(":", 1) for i in refs)

    def _format(self):
        """Process text"""
        self.data = []
        links = (i for i in self._links())
        refs = self._refs()
        for n, link in enumerate(links):
            text, ref = link
            ref_num = ''.join(("[",str(n+1),"]: "))
            if ref in refs:
                url = refs.get(ref).strip()
                formd_ref = f'{ref_num}{url}'
                formd_text = f'{text}{ref_num}'
                self.data.append([formd_text, formd_ref])
            elif text in refs:
                url = refs.get(text).strip()
                formd_ref = f'{ref_num}{url}'
                formd_text = f'{text}{ref_num}'
                self.data.append([formd_text, formd_ref])
            elif ref not in refs:
                # remove the leading/training parens
                parse_ref = ref[1:-1]
                formd_ref = f'{ref_num}{parse_ref}'
                formd_text = f'{text}{ref_num}'
                self.data.append([formd_text, formd_ref])

    def inline_md(self):
        """Generate inline Markdown"""
        self._format()
        if not self.data:
            yield self.text
            return
        text_link = iter([''.join((_[0].split("][", 1)[0],
            "](", _[1].split(":", 1)[1].strip(), ")")) for _ in self.data])
        formd_text = self._sub_unprotected(
            self.match_links, self.text, lambda _: next(text_link),
            allow_contained=True, validator=self._valid_link_match)
        formd_md = self._sub_unprotected(self.match_refs, formd_text,
                                     lambda _: '',
                                     validator=self._valid_reference_match).rstrip()
        yield formd_md

    def ref_md(self):
        """Generate referenced Markdown"""
        self._format()
        if not self.data:
            yield self.text
            return
        ref_nums = iter([_[0].rstrip(" :") for _ in self.data])
        formd_text = self._sub_unprotected(
            self.match_links, self.text, lambda _: next(ref_nums),
            allow_contained=True, validator=self._valid_link_match)
        formd_refs = self._sub_unprotected(self.match_refs, formd_text,
                                       lambda _: '',
                                       validator=self._valid_reference_match).rstrip()
        references = (i[1] for i in self.data)
        formd_md = '\n'.join((formd_refs,
                              '\n', '\n'.join(i for i in references)))
        yield formd_md

    def flip(self):
        """Convert Markdown to the opposite style of the first text link"""
        first_match = next(self._unprotected_matches(
            self.match_links, self.text, allow_contained=True,
            validator=self._valid_link_match),
                           None)
        if first_match is None:
            return self.text
        if ')' in first_match.group(0):
            return self.ref_md()
        return self.inline_md()


def main():
    description = 'formd: A (for)matting (M)ark(d)own tool.'
    p = argparse.ArgumentParser(description=description)
    p.add_argument('-r', '--ref', help="convert text to referenced Markdown",
                   action='store_true', default=False)
    p.add_argument('-i', '--inline', help="convert text to inline Markdown",
                   action='store_true', default=False)
    p.add_argument('-f', '--flip', help="convert to opposite style Markdown",
                   action='store_true', default=True)
    args = p.parse_args()
    md = stdin.read()
    text = ForMd(md)
    if (args.inline):
        [stdout.write(t) for t in text.inline_md()]
    elif (args.ref):
        [stdout.write(t) for t in text.ref_md()]
    elif (args.flip):
        [stdout.write(t) for t in text.flip()]

if __name__ == '__main__':
    main()
