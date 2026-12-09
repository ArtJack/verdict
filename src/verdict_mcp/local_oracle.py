"""What a counterfactual must show before the local tier files a claim as `proven`.

Until 0.96.3 a probe was `proven` when flipping the cited line changed the value. That shows
the line matters, not that the value at HEAD is wrong. Verdict's own run 24 filed VERDICT-F-89
(Major) that way: `_qa_root_for(project, repo)` returns one root for every repo, the model
called that a defect, changed the line to append `repo`, and the value moved. Nothing in the
file says the root depends on the repo.

A value that moves is now only the first half. The probe also names the rule the code is said
to break, copied word for word from the file's comments or docstrings, and the harness finds it
there itself (`stated_blocks`, `quoted`). Then a separate call says what the call must return
under that rule (`JUDGE_Q`). It is shown the rule, the signature and the call, and not the claim,
the body or the fix. `proven` needs that value to differ from HEAD's and to equal what the
flipped line returns (`verdict_of`). Anything short of that is `unconfirmed`: the line matters,
the defect is not shown, and the claim is a lead for a run that can judge it, not a finding.
"""
from __future__ import annotations

import ast
import io
import textwrap
import tokenize
import unicodedata

# A rule is a sentence, not a word that also happens to sit in a comment.
MIN_RULE_WORDS = 3
_QUOTE_MARKS = " \t\r\n\"'`#“”‘’«»"
# Tokens that may sit between two pieces of one implicitly joined string.
_BETWEEN_PIECES = {tokenize.NL, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT}
_STRING_PIECES = {tokenize.STRING} | {getattr(tokenize, name) for name in
                                      ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END")
                                      if hasattr(tokenize, name)}

JUDGE_Q = """A rule, quoted from a program's own documentation:

  "{rule}"

The function it documents:

  {signature}

Under this rule alone, what must this call return? The module is imported as `m`.

  {call}

You are not shown how the function is written, and should not guess. If the rule does not
settle the value, say so.

Reply with JSON only:
{{"settled": true or false, "value": <the value the rule requires, or null>}}

Write the value as JSON. A value JSON cannot hold, such as a Path or a Decimal, goes in a
string the way Python prints its repr, e.g. "Decimal('2.68')"."""


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def _literal(token: str) -> str:
    """A string token's text, prefix and quotes off."""
    try:
        value = ast.literal_eval(token)
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        value = token.lstrip("rRbBuUfF").strip("'\"")
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)


def stated_blocks(source: str) -> list | None:
    """What a Python file says in words, as a list of blocks.

    Each run of comments on adjacent lines is one block. Each string literal is one block,
    with docstrings included and implicitly joined pieces kept together. Spacing is collapsed
    and case folded. Code is not a rule, because the code is what is under test. Returns None
    when the file cannot be tokenized, so an unreadable file is never read as one that states
    nothing."""
    blocks: list = []
    comment: list = []
    pieces: list = []
    last_comment_row = None

    def close(parts: list) -> None:
        if parts:
            blocks.append(_norm(" ".join(parts)))
            parts.clear()

    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.COMMENT:
                if last_comment_row is None or tok.start[0] != last_comment_row + 1:
                    close(comment)
                comment.append(tok.string.lstrip("#"))
                last_comment_row = tok.start[0]
            if tok.type in _STRING_PIECES:
                if tok.type == tokenize.STRING:
                    pieces.append(_literal(tok.string))
                elif tok.type == getattr(tokenize, "FSTRING_MIDDLE", None):
                    pieces.append(tok.string)
            elif tok.type not in _BETWEEN_PIECES:
                close(pieces)
    except (tokenize.TokenError, SyntaxError):
        return None
    close(comment)
    close(pieces)
    return blocks


def quoted(rule, blocks: list) -> bool:
    """`rule` is in one of the file's stated blocks, word for word.

    Surrounding quote marks, a leading `#` and a closing full stop are dropped first, and
    spacing and case are ignored. The quote needs at least `MIN_RULE_WORDS` words."""
    if not isinstance(rule, str):
        return False
    text = _norm(rule).strip(_QUOTE_MARKS).rstrip(".…").strip(_QUOTE_MARKS)
    return len(text.split()) >= MIN_RULE_WORDS and any(text in block for block in blocks)


def signature(source: str) -> str:
    """The `def` line of a function, without its body: the judge reads the rule, not the code."""
    text = textwrap.dedent(source)
    first = text.strip().splitlines()[0].strip() if text.strip() else ""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return first
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            head = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
            returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""
            return f"{head} {node.name}({ast.unparse(node.args)}){returns}:"
    return first


def same(a, b) -> bool:
    """Equal as values a probe can print: 18 and 18.0 are the same number, but True is not 1,
    and a string is never a number."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return type(a) is type(b) and a == b


def judged(model, rule: str, source: str, call: str) -> tuple:
    """(settled, value): what a call must return under `rule`, asked of a call that sees the
    rule, the signature and the call, and nothing else."""
    answer = model.ask_json(JUDGE_Q.format(rule=rule.strip(), signature=signature(source),
                                           call=call), max_tokens=400)
    if not isinstance(answer, dict) or answer.get("settled") is not True or "value" not in answer:
        return False, None
    return True, answer["value"]


def verdict_of(model, rule, source: str, file_text: str, call: str, before, after) -> tuple:
    """(status, reason, expected) for a probe whose value moved when the line was flipped."""
    blocks = stated_blocks(file_text)
    if blocks is None:
        return ("unconfirmed", "the value follows the line, but the file could not be read for "
                "the rules it states", None)
    if not quoted(rule, blocks):
        return ("unconfirmed", "the value follows the line, but no rule in the file's comments "
                "or docstrings, quoted word for word, says the value at HEAD is wrong", None)
    settled, expected = judged(model, rule, source, call)
    if not settled:
        return ("unconfirmed", "the value follows the line, but the quoted rule does not settle "
                "what the call must return", None)
    if same(before, expected):
        return ("unconfirmed", "at HEAD the call already returns what the quoted rule asks for, "
                "so the probe does not reach the claim", expected)
    if not same(after, expected):
        return ("unconfirmed", "HEAD breaks the quoted rule, but the flipped line does not give "
                "what the rule asks for either", expected)
    return ("proven", "HEAD breaks the rule the file states, and the flipped line keeps it",
            expected)
