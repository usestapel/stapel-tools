"""Matching private names in text, however they are spelled.

The matching engine of ``stapel-exposure-lint``; standard library only.
Text and names are reduced to the same form: compatibility characters, case,
accents and invisible characters are folded, everything that is not a letter or
a digit is a separator, separators inside a name do not matter, and Latin,
Cyrillic and Greek letters that look alike are equal, whichever of them is listed.

The list format is that of `stapel-exposure-lint`: a name per line, `#` starts a
comment, `!text` is an exception. A second list may add spelling variants.
An exception covers whole tokens only: `!acme-widget` excuses `acme-widget`, not
`acme-widgets` and not `acme-widget.example`. Its parts may be joined by `.`, `_`,
`-` or nothing, else only by what the exception itself has there: not `acme widget`.

A match written wholly in another script than the entry is a coincidence of
shapes more often than a disguise, so it must have no separator the entry lacks.

Not recognised unless listed as a spelling of its own: transliterations and other
differently written forms, `\\x` escapes, double URL-encoding, base64, digits
for letters, and a one-word name that is both glued to a preceding letter and
broken by a separator (`myzyx-corp` for `zyxcorp`).

Nothing here returns or prints a name: a match is a line number and the position
of the entry in the list.
"""

from __future__ import annotations

import html
import os
import re
import unicodedata
from bisect import bisect_right
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote

LIST_ENV = "STAPEL_PRIVATE_NAMES_FILE"
EXTRA_ENV = "STAPEL_PRIVATE_NAMES_EXTRA_FILE"
DEFAULT_LIST = Path("~/.stapel/private-names")

#: Characters that draw nothing but are not in category Cf.
_BLANK = frozenset([0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x3164, 0xFFA0])

#: Latin letters that Unicode does not decompose.
_PLAIN = {"ı": "i", "ɑ": "a", "ɡ": "g", "ł": "l", "ø": "o", "đ": "d"}

#: A Latin letter and what is drawn like it, in print, capitals or italics.
_ALIKE = {
    "a": "аα", "b": "вьъбβ", "c": "сϲ", "d": "ԁд", "e": "еєε", "f": "ғϝ", "g": "ԍдг", "h": "нһη",
    "i": "іι", "j": "ј", "k": "кκ", "l": "ӏілι", "m": "мтμ", "n": "пилην", "o": "оοσθ", "p": "рρ",
    "q": "ԛ", "r": "гя", "s": "ѕ", "t": "тτ", "u": "ицυμ", "v": "ѵνυ", "w": "шщԝω", "x": "хχж",
    "y": "учүγυ", "z": "зζ",
}  # fmt: skip


def _script(letter: str) -> str:
    return "latin" if letter.isascii() else "greek" if "\u0370" <= letter < "\u0400" else "cyrillic"


def _partners() -> dict[str, str]:
    """For each letter, itself and its look-alikes of the other scripts."""
    out: dict[str, set[str]] = {}
    for latin, others in _ALIKE.items():
        group = latin + others
        for letter in group:
            alike = {o for o in group if _script(o) != _script(letter)}
            out.setdefault(letter, {letter}).update(alike)
    return {letter: "".join(sorted(alike)) for letter, alike in out.items()}


def _coarse_table() -> dict[int, str]:
    """One representative per set of connected letters, for a quick first test."""
    root: dict[str, str] = {}

    def find(letter: str) -> str:
        while root.setdefault(letter, letter) != letter:
            letter = root[letter]
        return letter

    for latin, others in _ALIKE.items():
        for other in others:
            root[find(other)] = find(latin)
    return {ord(letter): find(letter) for letter in list(root)}


_PARTNERS = _partners()
_COARSE = _coarse_table()
#: From this length on a match in another script is no accident.
_LONG = 6


class _Fold(dict):
    """Per-character normalisation, computed on first use."""

    def __missing__(self, code: int) -> str:
        out = []
        for ch in unicodedata.normalize("NFKD", unicodedata.normalize("NFKD", chr(code)).casefold()):
            category = unicodedata.category(ch)
            if category in ("Cf", "Mn", "Me") or ord(ch) in _BLANK:
                continue
            out.append(_PLAIN.get(ch, ch) if ch.isalnum() else " ")
        self[code] = "".join(out)
        return self[code]


_FOLD = _Fold()
#: Kinds of separator runs, for exceptions: what may join the parts of one token
#: (`acme-widget.example` is one), other punctuation, punctuation with white space.
_JOINER, _PUNCTUATION, _MIXED = "\x00", "\x01", "\x02"
_JOINING = (".", "_", "-", "\u2010")


class _Marked(_Fold):
    """`_FOLD`, but with the kinds of separators told apart."""

    def __missing__(self, code: int) -> str:
        folded = _FOLD[code]
        if folded == " " and not chr(code).isspace():
            joins = unicodedata.normalize("NFKD", chr(code)) in _JOINING
            folded = _JOINER if joins else _PUNCTUATION
        self[code] = folded
        return folded


_MARKED = _Marked()
_MARKS = " " + _JOINER + _PUNCTUATION + _MIXED
_RUN = re.compile(f"[{_MARKS}]{{2,}}")
_TO_SPACE = str.maketrans(dict.fromkeys(_MARKS, " "))


def _marked(line: str) -> str:
    """`normalise(line)`, with one mark for the kind of each separator run; runs
    at the ends are kept."""
    return _RUN.sub(
        lambda m: m[0][0] if len(set(m[0])) == 1 else _MIXED if " " in m[0] else _PUNCTUATION,
        line.translate(_MARKED),
    )


def normalise(text: str) -> str:
    """Letters and digits, with one space for every run of anything else."""
    return " ".join(text.translate(_FOLD).split())


_ESCAPE = re.compile(r"\\(?:u([0-9a-fA-F]{4})|[nrt])")


def _unescaped(text: str) -> str:
    """The text behind JSON, URL and HTML escapes."""
    if "\\" in text:
        text = _ESCAPE.sub(lambda m: chr(int(m[1], 16)) if m[1] else " ", text)
    if "%" in text:
        text = unquote(text)
    return html.unescape(text) if "&" in text else text


def strings(value: object) -> Iterator[str]:
    """Every key and value of a JSON document as text."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from strings(item)
    elif value is not None:
        yield str(value)


def _coarse(normal: str) -> str:
    return normal.replace(" ", "").translate(_COARSE)


def _letters(text: str) -> str:
    return " ?".join(map(_letter, text))


def _letter(ch: str) -> str:
    return f"[{_PARTNERS[ch]}]" if ch in _PARTNERS else re.escape(ch)


class _Name:
    def __init__(self, normal: str) -> None:
        self.coarse = _coarse(normal)
        words = " ?".join("".join(map(_letter, word)) for word in normal.split())
        # As written, inside a longer word too; or spread over several words,
        # and then from the start of a word: "ac me", not "mac me".
        spread = _letters(normal.replace(" ", ""))
        self.pattern = re.compile(rf"(?:{words}|(?<!\S){spread})")
        self.as_written = re.compile(words)
        self.scripts = {_script(ch) for ch in normal if ch.isalpha()}
        self.long = len(normal.replace(" ", "")) >= _LONG

    def accepts(self, text: str, start: int, end: int) -> bool:
        """Whether the match at `text[start:end]` is the name and no accident."""
        match = text[start:end]
        if not self.scripts or self.scripts & {_script(ch) for ch in match if ch.isalpha()}:
            return True
        # Written wholly in another script: "no team" looks like a Cyrillic word.
        return bool(self.as_written.fullmatch(match)) and (self.long or _whole(text, start, end))


def _exception(text: str) -> re.Pattern | None:
    """An exception as a pattern over `_marked` text, for whole tokens."""
    out = ""
    for ch in _marked(text).strip(_MARKS):
        if ch in _MARKS:
            out += "[" + re.escape(_JOINER + ch) + "]?"
        else:
            out += _letter(ch)
    # At its ends the text ends, or a separator that joins nothing.
    edge = f"[^ {_PUNCTUATION}{_MIXED}]"
    return re.compile(f"(?<!{edge}){out}(?!{edge})") if out else None


class Names:
    def __init__(self, names: list[str], exceptions: list[str] = ()) -> None:
        #: The names in the compared form, in list order: a match points here.
        self.entries = [n for n in dict.fromkeys(map(normalise, names)) if n]
        self._names = [_Name(n) for n in self.entries]
        self._exceptions = [p for p in map(_exception, dict.fromkeys(exceptions)) if p]
        #: How many list files were read, and whether one of them held variants.
        self.files = 0
        self.variants = False

    def __bool__(self) -> bool:
        return bool(self._names)

    def hit(self, text: str) -> bool:
        """Whether a name occurs in `text` outside the listed exceptions."""
        return bool(self.find(text))

    def find(self, text: str) -> list[tuple[int, int]]:
        """`(line, entry)` for every line a listed name starts on.

        Lines count from 1; `entry` is the position in `entries`. A name broken
        by a line break is reported on the line where it starts. One entry per
        line: the first in list order."""
        found: dict[int, int] = {}
        plain = _unescaped(text)
        for form, decode in ((text, False), (plain, True)):
            if decode and plain == text:
                continue
            coarse = _coarse(normalise(form))
            suspects = [i for i, name in enumerate(self._names) if name.coarse in coarse]
            if suspects:
                for line, entry in self._locate(text, suspects, decode):
                    found[line] = min(entry, found.get(line, entry))
        return sorted(found.items())

    def _locate(self, text: str, suspects: list[int], decode: bool) -> Iterator[tuple[int, int]]:
        starts, numbers, marked = [], [], ""
        for number, line in enumerate(text.splitlines(), 1):
            raw = _marked(_unescaped(line) if decode else line)
            part = raw.strip(_MARKS)
            if part:
                starts.append(len(marked))
                numbers.append(number)
                # A hyphen before the line break joins; other punctuation does not.
                tail = raw[-1] if raw[-1] in _MARKS else " "
                if tail == _JOINER and not line.endswith("-"):
                    tail = _MIXED
                marked += part + tail
        marked = marked.rstrip(_MARKS)
        normal = marked.translate(_TO_SPACE)
        allowed = [m.span() for e in self._exceptions for m in e.finditer(marked)]
        for entry in suspects:
            name, at = self._names[entry], 0
            while match := name.pattern.search(normal, at):
                start, end = match.span()
                at = start + 1  # what is refused here may overlap what is not
                if name.accepts(normal, start, end) and not any(
                    a <= start and end <= b for a, b in allowed
                ):
                    at = end
                    yield numbers[bisect_right(starts, start) - 1], entry


def _whole(text: str, start: int, end: int) -> bool:
    return text[max(start - 1, 0) : start] in ("", " ") and text[end : end + 1] in ("", " ")


class ListMissing(RuntimeError):
    """There is nothing to check against. The message holds no path or name."""


def _read(path: Path, what: str) -> tuple[list[str], list[str]]:
    try:
        text = path.expanduser().read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ListMissing(f"the {what} is missing") from None
    except (OSError, UnicodeError):
        raise ListMissing(f"the {what} is unreadable") from None
    lines = [line for raw in text.splitlines() if (line := raw.split("#", 1)[0].strip())]
    plain = [line for line in lines if not line.startswith("!") and normalise(line)]
    return plain, [line[1:] for line in lines if line.startswith("!")]


def load(names_file: Path | None = None, extra_file: Path | None = None) -> Names:
    """The owner's list and, if one is configured, the list of variants."""
    main = names_file or Path(os.environ.get(LIST_ENV) or DEFAULT_LIST)
    plain, exceptions = _read(main, "list of private names")
    if not plain:
        raise ListMissing("the list of private names is empty")
    extra = extra_file or os.environ.get(EXTRA_ENV)
    if extra:
        more, more_exceptions = _read(Path(extra), "list of name variants")
        if not more:
            raise ListMissing("the list of name variants is empty")
        plain, exceptions = plain + more, exceptions + more_exceptions
    names = Names(plain, exceptions)
    names.variants = bool(extra)
    names.files = len({Path(p).expanduser().resolve() for p in (main, extra) if p})
    return names
