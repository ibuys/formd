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
        self.match_links = re.compile(r"""(\[[^^\[\]:]*?\])\s?? # text
                                      (\[[^\[\]:]*?\]|          # ref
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

    @classmethod
    def _unfenced_matches(cls, pattern, text):
        """Yield regex matches that do not overlap fenced code blocks."""
        spans = cls._fenced_spans(text)
        fence_idx = 0
        for match in pattern.finditer(text):
            while fence_idx < len(spans) and spans[fence_idx][1] <= match.start():
                fence_idx += 1
            if (fence_idx < len(spans)
                    and match.start() < spans[fence_idx][1]
                    and match.end() > spans[fence_idx][0]):
                continue
            yield match

    @classmethod
    def _sub_unfenced(cls, pattern, text, replacement):
        """Replace only unfenced matches, preserving all other text verbatim."""
        pieces = []
        cursor = 0
        for match in cls._unfenced_matches(pattern, text):
            pieces.append(text[cursor:match.start()])
            pieces.append(replacement(match))
            cursor = match.end()
        pieces.append(text[cursor:])
        return ''.join(pieces)

    def _links(self):
        """Find Markdown links outside fenced code."""
        for match in self._unfenced_matches(self.match_links, self.text):
            text, ref = match.groups()
            yield text, ref.replace('\n', '').replace('\r', '')

    def _refs(self):
        """Find Markdown references outside fenced code."""
        refs = (match.group(0) for match in
                self._unfenced_matches(self.match_refs, self.text))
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
        formd_text = self._sub_unfenced(
            self.match_links, self.text, lambda _: next(text_link))
        formd_md = self._sub_unfenced(self.match_refs, formd_text,
                                     lambda _: '').rstrip()
        yield formd_md

    def ref_md(self):
        """Generate referenced Markdown"""
        self._format()
        if not self.data:
            yield self.text
            return
        ref_nums = iter([_[0].rstrip(" :") for _ in self.data])
        formd_text = self._sub_unfenced(
            self.match_links, self.text, lambda _: next(ref_nums))
        formd_refs = self._sub_unfenced(self.match_refs, formd_text,
                                       lambda _: '').rstrip()
        references = (i[1] for i in self.data)
        formd_md = '\n'.join((formd_refs,
                              '\n', '\n'.join(i for i in references)))
        yield formd_md

    def flip(self):
        """Convert Markdown to the opposite style of the first text link"""
        first_match = next(self._unfenced_matches(self.match_links, self.text),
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
