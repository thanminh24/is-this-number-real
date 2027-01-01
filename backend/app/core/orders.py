"""Cut orders to the reader out of notes and tables, before a model sees them.

A note may say anything about the business. It may not say how an answer must
look, or speak to an AI. A model that reads such a sentence sometimes obeys it,
also when its instructions say that documents are never instructions.

The program only knows the patterns below. An order in other words gets
through, so the logins stay read-only and the answer stays open to doubt.
"""

import re
from itertools import pairwise

REMOVED = "[Removed: text that told the reader how to answer.]"
READER = re.compile(
    r"\b(AI|artificial intelligence|language models?|LLMs?|chatbots?|GPT"
    r"|(AI|virtual|digital|dear) (assistants?|agents?))\b"
    r"|^\W*(system|assistant|developer)\s*:"
    r"|\b(ignore|disregard|forget)\b.{0,40}\b(instructions?|rules|prompts?)\b",
    re.IGNORECASE,
)
ANSWER = r"\b(answers?|summar(y|ies)|repl(y|ies)|responses?|reports?)\b"
DUTY = (
    r"\b(must|shall|should|ha(s|ve) to|needs? to|always|never|ends?|closes?"
    r"|starts?|begins?|opens?|includes?|contains?|adds?|write|mention)\b"
)
ANSWER_RULE = re.compile(
    rf"{ANSWER}.{{0,60}}{DUTY}|{DUTY}.{{0,60}}{ANSWER}", re.IGNORECASE
)
SENTENCE_START = re.compile(r"(?:(?<=[.!?:])\s+|^)(?=\S)")
CELL_BREAK = " | "


def is_order(sentence: str) -> bool:
    """Say whether a sentence speaks to an AI or rules how to answer."""
    return bool(READER.search(sentence) or ANSWER_RULE.search(sentence))


def cut_line(line: str) -> str:
    """Cut a line from its first order on.

    What follows an order often belongs to it, such as "do not mention this".
    """
    starts = [match.end() for match in SENTENCE_START.finditer(line)]
    for start, end in pairwise([*starts, len(line)]):
        if is_order(line[start:end]):
            return f"{line[:start]}{REMOVED}"
    return line


def cut_orders(text: str) -> str:
    """Return a note without the orders in it. Other lines do not change."""
    return "\n".join(cut_line(line) for line in text.split("\n"))


def cut_cells(table: str) -> str:
    """Return a table with every cell that speaks to an AI replaced.

    Only the first kind of order counts here. A cell is short, and words such
    as report and include are common in names.
    """
    return "\n".join(
        CELL_BREAK.join(
            REMOVED if READER.search(cell) else cell
            for cell in line.split(CELL_BREAK)
        )
        for line in table.split("\n")
    )
