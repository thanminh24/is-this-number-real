"""Search a folder of text documents by key words."""

import re
from pathlib import Path

MOST_MATCHES = 8
PREVIEW_LENGTH = 220
MAX_DOCUMENT_LENGTH = 30_000
SHORTEST_WORD = 3


def is_useful(word: str) -> bool:
    """Leave out short words, but keep every number."""
    return len(word) >= SHORTEST_WORD or word.isdigit()


def split_words(text: str) -> set[str]:
    """Return the different useful words of a text in small letters."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {word for word in words if is_useful(word)}


class DocumentFolder:
    """Only the .md files directly inside the folder can be read."""

    def __init__(self, folder: Path) -> None:
        """Read every document once."""
        self._texts = {
            path.name: path.read_text() for path in sorted(folder.glob("*.md"))
        }

    @property
    def names(self) -> list[str]:
        """The file names, in order."""
        return list(self._texts)

    def read(self, name: str) -> str:
        """Return the text of one document, up to the length limit.

        Raises:
            KeyError: There is no such document.
        """
        return self._texts[name][:MAX_DOCUMENT_LENGTH]

    def search(self, words: str) -> str:
        """Find documents by words.

        Args:
            words: Any text. Only its words count, not their order.

        Returns:
            How many documents match, then the name and first lines of the best
            ones. The more different words a document holds, the higher it comes.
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
