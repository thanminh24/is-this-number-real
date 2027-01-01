"""Search a folder of text documents by key words."""

import re
from pathlib import Path

from app.core.orders import cut_orders

MOST_MATCHES = 8
PREVIEW_LENGTH = 220
LONGEST_PART = 30_000
SHORTEST_WORD = 3


def is_useful(word: str) -> bool:
    """Leave out short words, but keep every number."""
    return len(word) >= SHORTEST_WORD or word.isdigit()


def split_words(text: str) -> set[str]:
    """Return the different useful words of a text in small letters."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {word for word in words if is_useful(word)}


def split_long(name: str, text: str) -> dict[str, str]:
    """Split a long text into parts that can be found and read one by one.

    Args:
        name: The name of the document.
        text: All of its text.

    Returns:
        The text under its name, or each part under a name that tells how
        many parts there are. A part ends at a line end where it can.
    """
    parts = []
    while len(text) > LONGEST_PART:
        end = text.rfind("\n", 0, LONGEST_PART) + 1 or LONGEST_PART
        parts.append(text[:end])
        text = text[end:]
    if not parts:
        return {name: text}
    parts.append(text)
    return {
        f"{name} (part {number} of {len(parts)})": part
        for number, part in enumerate(parts, start=1)
    }


class DocumentFolder:
    """Only the .md files directly inside the folder can be read."""

    def __init__(self, folder: Path) -> None:
        """Read every document once, without orders to the reader."""
        self._texts: dict[str, str] = {}
        for path in sorted(folder.glob("*.md")):
            self._texts |= split_long(path.name, cut_orders(path.read_text()))

    @property
    def names(self) -> list[str]:
        """The names of the documents and their parts, in order."""
        return list(self._texts)

    def read(self, name: str) -> str:
        """Return the text of one document, or of one part of a long one.

        Raises:
            KeyError: There is no such document.
        """
        return self._texts[name]

    def search(self, words: str) -> str:
        """Find documents by words.

        Args:
            words: Any text. Only its words count, not their order.

        Returns:
            How many documents match, then the name and first lines of the best
            ones. A document that holds more of the words comes higher.
        """
        wanted = split_words(words)
        counts = {
            name: len(wanted & split_words(f"{name} {text}"))
            for name, text in self._texts.items()
        }
        found = sorted(
            (name for name, count in counts.items() if count),
            key=lambda name: counts[name],
            reverse=True,
        )
        head = f"{len(found)} of {len(self._texts)} documents match."
        return "\n\n".join([head, *map(self._preview, found[:MOST_MATCHES])])

    def _preview(self, name: str) -> str:
        text = " ".join(self._texts[name].split())
        return f"[{name}] {text[:PREVIEW_LENGTH]}"
