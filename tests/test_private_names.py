"""How private names are recognised. Every name here is invented."""

from __future__ import annotations

import pytest

from stapel_tools.private_names import ListMissing, Names, load, strings

CYRILLIC = "ромашкин"
#: Drawn like "noteam": ordinary Latin prose spells it across two words.
SYLLABLES = "Потеам"
NAMES = Names(["Zyxcorp", "Vexo Plim", "acme", CYRILLIC, SYLLABLES], ["acme public licence"])

#: Spelling class -> texts that hold a listed name.
FOUND = {
    "as listed": ["Zyxcorp", "Vexo Plim", "for zyxcorp."],
    "case": ["ZYXCORP", "vexo PLIM"],
    "space": ["zyx corp", "vexo  plim"],
    "joined": ["VexoPlim", "vexoplim"],
    "hyphen": ["zyx-corp", "vexo-plim"],
    "underscore": ["ZYX_CORP", "vexo_plim"],
    "dot": ["zyx.corp", "vexo.plim"],
    "line break": ["zyx\ncorp", "vexo\n# plim", "vexo\r\n  plim"],
    "spaced letters": ["Z y x c o r p", "a c m e"],
    "invisible characters": ["zyx\u200bco\u2060rp", "zyx\u00adcorp", "zyx\ufe0fcorp", "zyx\u3164corp"],
    "fullwidth": ["Ｚｙｘｃｏｒｐ", "ｖｅｘｏ　ｐｌｉｍ"],
    "accents": ["Zyxcórp", "Zy\u0308xcorp"],
    "some Cyrillic letters": ["zyxсоrp", "vехо plim"],
    "all Cyrillic": ["зухсогр", "ЗУХСОГР", "асме", "АСМЕ", "ѵехо рӏім", "зухсогра"],
    "Greek letters": ["zyxcοrρ", "αcmε"],
    "Latin letters in a Cyrillic name": ["рoмaшкин", "ромaшкинa"],
    "all Latin for a Cyrillic name": ["pomawkuh"],
    "inside a word": ["myzyxcorpapi", "Ромашкина", "xvexo plims"],
    "JSON escape": [r"\u007ayxcorp", r"vexo\nplim", r"\u0440\u043eмашкин"],
    "URL escape": ["vexo%20plim", "%7Ayxcorp"],
    "HTML entity": ["vexo&nbsp;plim", "zyx&#99;orp"],
}
CLEAN = [
    "mac meets", "component", "network", "under the ACME Public Licence", "vexing plimsolls",
    "ромашка", "роман машкин", "асмеять", "zyx and corp", "",
    "there is no team member", "no teams", "no-team", "no_team", "no\nteam", "а с м е",
]  # fmt: skip


@pytest.mark.parametrize(("kind", "text"), [(k, t) for k, texts in FOUND.items() for t in texts])
def test_found(kind, text):
    assert NAMES.hit(text), kind
    assert NAMES.hit(f"This was first done for {text} in spring."), kind


@pytest.mark.parametrize("text", CLEAN)
def test_clean(text):
    assert not NAMES.hit(text)


def test_a_separator_in_another_script_only_where_the_entry_has_one():
    assert NAMES.hit("noteam") and NAMES.hit("по теам") and NAMES.hit("no tеam")  # one Cyrillic e
    assert NAMES.hit("ѵехо-рӏім") and not NAMES.hit("ѵе хо рӏім")
    # what is refused does not hide a hit that overlaps it
    assert Names(["анаана"]).find("aha ahaaha") == [(1, 0)]


def test_an_exception_covers_only_itself():
    assert NAMES.hit("acme and the ACME public licence")


def test_strings_of_a_document():
    assert list(strings({"a": [1, None, {"b": "c"}]})) == ["a", "1", "b", "c"]


def test_the_lists(tmp_path, monkeypatch):
    main, extra = tmp_path / "names", tmp_path / "extra"
    main.write_text("# comment\nZyxcorp  # why\n!zyxcorp licence\n")
    names = load(main)
    assert names.hit("zyxcorp") and not names.hit("zyxcorp licence")
    assert (names.files, names.variants) == (1, False)
    with pytest.raises(ListMissing, match="variants is missing"):
        load(main, extra)
    extra.write_text("# nothing\n")
    with pytest.raises(ListMissing, match="variants is empty"):
        load(main, extra)
    extra.write_text("зикскорп\n")
    monkeypatch.setenv("STAPEL_PRIVATE_NAMES_EXTRA_FILE", str(extra))
    names = load(main)
    assert names.hit("зикскорпа") and (names.files, names.variants) == (2, True)
    for text in (None, "", "# only a comment\n", "!exception\n"):
        absent = tmp_path / "other"
        if text is not None:
            absent.write_text(text)
        with pytest.raises(ListMissing) as caught:
            load(absent)
        assert str(tmp_path) not in str(caught.value)


# ------------------------------------------------------------- against the old engine

#: What the lint did before 0.92.4: a lower-cased substring, line by line.
def _old_hit(text: str) -> bool:
    return any(name in line.lower()
               for line in text.splitlines() for name in ("zyxcorp", "vexo plim", CYRILLIC))


#: One spelling per class the old engine let through.
MISSED_BEFORE = {
    "fullwidth": "Ｚｙｘｃｏｒｐ",
    "zero-width": "zyx\u200bcorp",
    "space": "zyx corp",
    "hyphen": "vexo-plim",
    "underscore": "VEXO_PLIM",
    "line break": "vexo\nplim",
    "accents": "Zyxcórp",
    "Cyrillic letters in a Latin name": "zyxсоrp",
    "Greek letters in a Latin name": "zyxcοrρ",
    "Latin letters in a Cyrillic name": "рoмaшкин",
    "unicode escape": r"\u007ayxcorp",
    "URL escape": "vexo%20plim",
    "HTML entity": "zyx&#99;orp",
    "NFKC compatibility letters": "𝐳𝐲𝐱𝐜𝐨𝐫𝐩",
}


@pytest.mark.parametrize("kind", MISSED_BEFORE)
def test_inversion_the_old_engine_missed_it(kind):
    assert not _old_hit(MISSED_BEFORE[kind])
    assert NAMES.hit(MISSED_BEFORE[kind])


@pytest.mark.parametrize("text", ["ZYXCORP", "my.zyxcorp.example", "xvexo plims", "РОМАШКИНА"])
def test_what_the_old_engine_found_is_still_found(text):
    assert _old_hit(text) and NAMES.hit(text)


@pytest.mark.parametrize("text", [r"\x7ayxcorp", "vexo%2520plim", "enl4Y29ycA==", "2yxc0rp",
                                  "zikskorp"])
def test_documented_as_not_caught(text):
    """The limits the documentation states; when one falls, the text changes too."""
    assert not NAMES.hit(text)


def test_find_names_the_line_where_a_match_starts():
    names = Names(["zyxcorp", "vexo plim"])
    assert names.find("a\n\nvexo\nplim\nzyx%63orp\n") == [(3, 1), (5, 0)]


@pytest.mark.parametrize(("text", "hit"), [
    ("acme-widget", False), ("the acme-widget.", False), ("x/acme-widget/y", False),
    ("acme-widgets", True), ("acme-widget.example", True), ("my-acme-widget", True),
    ("acme-widget and acme", True), ("the acme-\nwidget", False),
])
def test_an_exception_covers_whole_tokens(text, hit):
    assert Names(["acme"], ["acme-widget"]).hit(text) is hit


@pytest.mark.parametrize(("exception", "text", "hit"), [
    ("kribs", "seen at Krib's fleet", True), ("kribs", "krib s", True), ("kribs", "k-ribs", True),
    ("kribs", "the kribs.", False),
    ("krib-kit", "at Krib. Kit of parts", True), ("krib-kit", "for Krib, kit it", True),
    ("krib-kit", "Krib: kit", True), ("krib-kit", "at Krib\nKit list", True),
    ("krib-kit", "at Krib.\nKit list", True), ("krib-kit", "krib kit", True),
    ("krib-kit", "krib - kit", True), ("krib-kit", "krib/kit", True),
    ("krib-kit", "krib-kit, KRIB_KIT, krib.kit, kribkit, krib\u2011kit", False),
    ("krib-kit", "krib-\n# kit", False), ("krib-kit", "krib-kit-\npro", True),
    ("krib kit", "krib kit, krib-kit, krib\n  kit", False), ("krib kit", "krib, kit", True),
    ("krib/kit", "@krib/kit", False), ("krib/kit", "krib kit", True),
    ("krib/kit", "krib, kit", True), ("krib, kit", "krib, kit", False),
])
def test_what_may_join_the_parts_of_an_exception(exception, text, hit):
    assert Names(["krib"], [exception]).hit(text) is hit
