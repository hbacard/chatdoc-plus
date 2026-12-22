"""Numbered passages shown to the model, and the [n] citations it writes back."""

import re
from typing import Any

# Citations as models write them: [1], [1, 3], [1][3], and variants such as 【1】 or [^1].
_VARIANTS = re.compile(r"【\^?(\d+)(?:†[^】]*)?】|\[\^(\d+)\]")
_CITATION = r"(?P<gap> ?)\[(?P<numbers>\d+(?:\s*[,;]\s*\d+)*)\](?!\()"
# Code and formulas are matched first so that `a[1]` or $[1, 2]$ is left alone.
_TOKENS = re.compile(
    r"(?P<skip>```.*?(?:```|\Z)|`[^`\n]*`|\$\$.*?\$\$|\$(?!\s)[^$\n]+?(?<!\s)\$(?!\d)|\\\[.*?\\\]|\\\(.*?\\\))"
    rf"|{_CITATION}",
    re.DOTALL,
)

Passage = dict[str, Any]


class Passages:
    """The passages given to the model during one answer. Numbers start at 1 and never change."""

    def __init__(self) -> None:
        self._items: list[Passage] = []
        self._numbers: dict[tuple[str, int, int, int], int] = {}

    def add(self, chunk: dict[str, Any]) -> tuple[int, bool]:
        """Register a passage. Returns its number, and whether it is new."""
        key = (chunk["source_id"], chunk["page"], chunk["start"], chunk["stop"])
        if key in self._numbers:
            return self._numbers[key], False
        fields = ("source_id", "source_name", "unit", "color", "page", "start", "stop", "text")
        self._items.append({name: chunk[name] for name in fields})
        self._numbers[key] = len(self._items)
        return len(self._items), True

    def finish(self, text: str) -> tuple[str, list[Passage]]:
        """Renumber citations in reading order and drop the ones that point to nothing."""
        order: dict[int, int] = {}

        def replace(match: re.Match[str]) -> str:
            if match["skip"] is not None:
                return match[0]
            numbers = [int(n) for n in re.findall(r"\d+", match["numbers"])]
            known = [n for n in numbers if 1 <= n <= len(self._items)]
            if not known:
                return ""
            return match["gap"] + "".join(f"[{order.setdefault(n, len(order) + 1)}]" for n in known)

        text = _VARIANTS.sub(lambda m: f"[{m[1] or m[2]}]", text)
        text = _TOKENS.sub(replace, text)
        return text.strip(), [{"n": new, **self._items[old - 1]} for old, new in order.items()]


def strip_citations(text: str) -> str:
    """Remove citation numbers from an earlier answer: they mean nothing in the next one."""
    return _TOKENS.sub(lambda m: m[0] if m["skip"] is not None else "", text)


def render_passage(number: int, passage: dict[str, Any], *, text: str | None = None) -> str:
    where = f"{passage['source_name']}, {passage['unit']} {passage['page']}"
    if passage.get("section"):
        where += f", section “{passage['section']}”"
    return f"[{number}] ({where})\n{passage['text'] if text is None else text}"
