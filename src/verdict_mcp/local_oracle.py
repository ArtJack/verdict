"""What a counterfactual must show before the local tier files a claim as `proven`.

Until 0.96.3 a probe was `proven` when flipping the cited line changed the value. That shows
the line matters, not that the value at HEAD is wrong. Verdict's own run 24 filed VERDICT-F-89
(Major) that way: `_qa_root_for(project, repo)` returns one root for every repo, the model
called that a defect, changed the line to append `repo`, and the value moved. Nothing in the
file says the root depends on the repo.

A value that moves is now only the first half. The probe also names the rule the code is said
to break, copied word for word from the file's comments or docstrings, and the harness finds it
there itself (`stated_blocks`, `quoted`). When the file states none that settles the call, the
project's nearest README is asked for the sentence instead and searched the same way
(`project_docs`, `SPEC_Q`, `doc_blocks`): a docstring that says "spec rule 4" leaves the rule to
the spec. Then a separate call says what the call must return under that rule (`JUDGE_Q`). It is
shown the rule, the signature and the call, and not the claim, the body or the fix. `proven`
needs that value to differ from HEAD's and to equal what the flipped line returns
(`verdict_of`). Anything short of that is `unconfirmed`: the line matters, the defect is not
shown, and the claim is a lead for a run that can judge it, not a finding.
"""
from __future__ import annotations

import ast
import io
import textwrap
import tokenize
import unicodedata
from pathlib import Path

# A rule is a sentence, not a word that also happens to sit in a comment.
MIN_RULE_WORDS = 3
# Emphasis and code marks are typography, not words: `**10 or more**` is quoted as "10 or more".
_MARKUP = str.maketrans("", "", "*`")
# Where a project states its rules when the file only points at them. Measured 2026-12-09
# (local eval, chat-120b, pricer seeded, n=3): with the file alone, the seeded threshold defect,
# whose rule is README.md's "orders of 10 or more units get 10% off", was proven in none of
# three runs; its docstring says only "(spec rule 4)".
README_NAMES = ("README.md", "README.rst", "README.txt", "README")
DOCS_PER_PROBE = 2
DOC_CHARS = 8000
_QUOTE_MARKS = " \t\r\n\"'`#“”‘’«»"
# Tokens that may sit between two pieces of one implicitly joined string.
_BETWEEN_PIECES = {tokenize.NL, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT}
_STRING_PIECES = {tokenize.STRING} | {getattr(tokenize, name) for name in
                                      ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END")
                                      if hasattr(tokenize, name)}

JUDGE_Q = """A rule, quoted from a program's own documentation:

  "{rule}"

A function of the same program:

  {signature}

Under this rule alone, what must this call return? The module is imported as `m`.

  {call}

You are not shown how the function is written, and should not guess. Settle the value only if
the rule, read as written, says what this call returns. A rule about something else, or one
that covers this call only by a stretch, does not settle it: say so.

Reply with JSON only:
{{"settled": true or false, "value": <the value the rule requires, or null>}}

Write the value as JSON. A value JSON cannot hold, such as a Path or a Decimal, goes in a
string the way Python prints its repr, e.g. "Decimal('2.68')"."""


SPEC_Q = """This project's own documentation, {name}, says:

--- {name} ---
{text}
--- end of {name} ---

A function of this project:

  {signature}
{docstring}
and a call to it, with the module imported as `m`:

  {call}

Copy, word for word, the one sentence of this documentation that states the rule this
function must follow for this call: the requirement that decides what the call returns. Do not
reword it and do not write a sentence of your own. If the documentation states no such rule, an
empty string.

Reply with JSON only:
{{"rule": "<the sentence, copied word for word, or an empty string>"}}"""


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).translate(_MARKUP).split()).casefold()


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


def doc_blocks(text: str) -> list:
    """What a document says, one block per paragraph: the lines between blank lines joined, so
    a sentence that wraps, or sits in a numbered list, or is set in bold, reads as it is
    quoted. Spacing is collapsed and case folded, as in `stated_blocks`."""
    blocks: list = []
    para: list = []
    for line in text.splitlines():
        if line.strip():
            para.append(line)
        elif para:
            blocks.append(_norm(" ".join(para)))
            para = []
    if para:
        blocks.append(_norm(" ".join(para)))
    return blocks


def project_docs(repo, rel: str) -> list:
    """The project's own READMEs from a file's directory up to the repository root, nearest
    first, as (path, text) pairs: at most `DOCS_PER_PROBE`, each cut to `DOC_CHARS`. A link is
    never read, so a README cannot hand the model a file from outside the tree."""
    root = Path(repo).resolve()
    here = (root / rel).resolve().parent
    if here != root and root not in here.parents:
        return []
    found: list = []
    while len(found) < DOCS_PER_PROBE:
        for name in README_NAMES:
            path = here / name
            if path.is_symlink() or not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")[:DOC_CHARS]
            except OSError:
                break
            if text.strip():
                found.append((path.relative_to(root).as_posix(), text))
            break
        if here == root:
            break
        here = here.parent
    return found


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


def _docstring(source: str) -> str:
    """A function's docstring, on one line, or an empty string."""
    try:
        tree = ast.parse(textwrap.dedent(source))
    except SyntaxError:
        return ""
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return " ".join((ast.get_docstring(node) or "").split())[:300]
    return ""


def spec_rule(model, name: str, text: str, source: str, call: str) -> str:
    """The sentence of a README that says what `call` must return, as the model copies it, or
    an empty string. The model is shown the README, the signature, the docstring and the call,
    and not the claim; `quoted` then checks the copy against the README itself."""
    doc = _docstring(source)
    answer = model.ask_json(SPEC_Q.format(name=name, text=text.strip(),
                                          signature=signature(source), call=call,
                                          docstring=f'\nIts docstring says: "{doc}"\n'
                                          if doc else ""), max_tokens=800)
    rule = answer.get("rule") if isinstance(answer, dict) else None
    return rule.strip() if isinstance(rule, str) else ""


def judged(model, rule: str, source: str, call: str) -> tuple:
    """(settled, value): what a call must return under `rule`, asked of a call that sees the
    rule, the signature and the call, and nothing else."""
    answer = model.ask_json(JUDGE_Q.format(rule=rule.strip(), signature=signature(source),
                                           call=call), max_tokens=800)
    if not isinstance(answer, dict) or answer.get("settled") is not True or "value" not in answer:
        return False, None
    return True, answer["value"]


def verdict_of(model, rule, source: str, file_text: str, call: str, before, after,
               docs=()) -> dict:
    """What a probe whose value moved when the line was flipped shows: `status` (`proven` or
    `unconfirmed`), `reason`, `expected` (the judged value, or None), `rule` (the sentence that
    was judged, else the one the probe offered) and `stated_in` ("the file", a README's path,
    or None).

    The file's own words come first. The READMEs in `docs` (`project_docs`) are asked, nearest
    first, only while no stated rule has settled the call. A settled rule ends the search either
    way: if HEAD already returns its value, or the flipped line misses it, the project has
    stated its rule and it does not say HEAD is wrong."""
    offered = rule.strip() if isinstance(rule, str) else ""
    result = {"status": "unconfirmed", "expected": None, "rule": offered, "stated_in": None}
    blocks = stated_blocks(file_text)
    if blocks is None:
        return {**result, "reason": "the value follows the line, but the file could not be read "
                                    "for the rules it states"}

    def candidates():
        yield "the file", offered, blocks
        for name, text in docs:
            yield name, spec_rule(model, name, text, source, call), doc_blocks(text)

    missing = []
    for where, text, where_blocks in candidates():
        if not quoted(text, where_blocks):
            offer = f'the sentence offered was "{text[:100]}"' if text else "none was offered"
            missing.append(f"{where} holds no rule quoted word for word ({offer})")
            continue
        settled, expected = judged(model, text, source, call)
        if not settled:
            missing.append(f'the rule {where} states ("{text[:100]}") does not settle what the '
                           f"call must return")
            continue
        found = {**result, "expected": expected, "rule": text, "stated_in": where}
        if same(before, expected):
            return {**found, "reason": f"at HEAD the call already returns what the rule {where} "
                                       f"states asks for, so the probe does not reach the claim"}
        if not same(after, expected):
            return {**found, "reason": f"HEAD breaks the rule {where} states, but the flipped "
                                       f"line does not give what the rule asks for either"}
        return {**found, "status": "proven",
                "reason": f"HEAD breaks the rule {where} states, and the flipped line keeps it"}
    return {**result, "reason": "the value follows the line, but no stated rule says the value "
                                "at HEAD is wrong: " + "; ".join(missing)}
