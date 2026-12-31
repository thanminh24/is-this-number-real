"""Let a person rename or delete one of their own chats."""

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.server.live import LiveRunner
from app.server.saved import SavedRuns

LONGEST_TITLE = 100
NO_CHAT = "This chat is not on this computer."
STILL_WORKING = "This chat is still working on a question. Wait until it ends."


class Title(BaseModel):
    """The new name of a chat."""

    title: str = Field(min_length=1, max_length=LONGEST_TITLE)


class OwnChats:
    """The chats on this computer. One chat has a file for every question."""

    def __init__(self, folder: Path) -> None:
        """Change chats in this folder. It may not exist yet."""
        self.folder = folder

    def find_files(self, thread: str) -> list[Path]:
        """Return the files of one chat, oldest first.

        Raises:
            KeyError: There is no such chat.
        """
        files = [
            path
            for path in sorted(self.folder.glob("*.json"))
            if json.loads(path.read_text()).get("thread", path.stem) == thread
        ]
        if not files:
            raise KeyError(thread)
        return files

    def rename(self, thread: str, title: str) -> None:
        """Write the new name into the first question of the chat.

        Raises:
            KeyError: There is no such chat.
        """
        first = self.find_files(thread)[0]
        entry = json.loads(first.read_text()) | {"title": title}
        first.write_text(json.dumps(entry, indent=2) + "\n")

    def delete(self, thread: str) -> None:
        """Remove every question and answer of the chat for good.

        Raises:
            KeyError: There is no such chat.
        """
        for path in self.find_files(thread):
            path.unlink()


def add_own_chats(app: FastAPI, folder: Path, runner: LiveRunner) -> None:
    """Add renaming and deleting a chat. Both return the new list."""
    chats = OwnChats(folder)
    saved = SavedRuns(folder)

    @app.patch("/api/chats/{thread}")
    def rename(thread: str, new: Title) -> list[dict]:
        try:
            chats.rename(thread, new.title)
        except KeyError:
            raise HTTPException(404, NO_CHAT) from None
        return saved.listed()

    @app.delete("/api/chats/{thread}")
    def delete(thread: str) -> list[dict]:
        working = runner.current()
        if working and working.thread == thread:
            raise HTTPException(409, STILL_WORKING)
        try:
            chats.delete(thread)
        except KeyError:
            raise HTTPException(404, NO_CHAT) from None
        return saved.listed()
