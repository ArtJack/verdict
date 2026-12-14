"""A function falls off its end only where Python can reach it.

On the 2026-12-12 replay of a range three caller findings were filed, and all three rested on a
None their callee could never return. One callee had become a retry loop, `while True:` around a
`try` that returns or raises; the other's last statement had become an `async with` whose body
returns. The check for a None that falls off the end read only the kind of the last statement,
so both seemed to gain one, and their callers were asked how they handled it.

Everything here is synthetic.
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp.local_contract import outcomes  # noqa: E402
from verdict_mcp.local_related import functions_in  # noqa: E402

from test_local_gate import gate_run, throwaway_root  # noqa: E402
from test_local_related import CALLER, Reader, repo_with  # noqa: E402


def ways_out(source):
    return outcomes(functions_in("m.py", source)[0].node)


RETRY = ('def fetch(url):\n'
         '    tries = 0\n'
         '    while True:\n'
         '        try:\n'
         '            return read(url)\n'
         '        except OSError:\n'
         '            tries += 1\n'
         '            if tries > 3:\n'
         '                raise\n')
SESSION = ('async def copy(item):\n'
           '    async with open_session() as session:\n'
           '        return await session.copy(item)\n')


def test_a_loop_that_never_ends_and_a_block_that_always_returns_do_not_fall_off_the_end():
    assert "return None" not in ways_out(RETRY), ways_out(RETRY)
    assert "return None" not in ways_out(SESSION), ways_out(SESSION)
    both = ('def pick(rows, key):\n'
            '    if key in rows:\n'
            '        return rows[key]\n'
            '    else:\n'
            '        raise KeyError(key)\n')
    assert "return None" not in ways_out(both)
    handled = ('def load(path):\n'
               '    try:\n'
               '        return read(path)\n'
               '    except OSError:\n'
               '        raise LookupError(path)\n')
    assert "return None" not in ways_out(handled)
    inner = ('def wait_for(jobs):\n'
             '    while True:\n'
             '        for job in jobs:\n'
             '            if not job.done:\n'
             '                break\n'
             '        else:\n'
             '            return jobs\n')
    assert "return None" not in ways_out(inner), "the `break` ends the inner loop, not the outer"


def test_an_end_python_can_reach_still_returns_none():
    bounded = RETRY.replace("while True:", "while tries < 3:")
    broken = RETRY.replace("                raise\n", "                break\n")
    suppressed = ('def first(rows):\n'
                  '    with suppress(IndexError):\n'
                  '        return rows[0]\n')
    logged = ('def load(path):\n'
              '    try:\n'
              '        return read(path)\n'
              '    except OSError:\n'
              '        log(path)\n')
    open_if = ('def pick(rows, key):\n'
               '    if key in rows:\n'
               '        return rows[key]\n')
    for source in (bounded, broken, suppressed, logged, open_if):
        assert "return None" in ways_out(source), source


STORE = ('def fetch_rates(url):\n'
         '    """Read the url."""\n'
         '    return read(url)\n\n\n'
         'def read(url):\n'
         '    return {"url": url, "total": 1}\n')
STORE_RETRIED = ('def fetch_rates(url):\n'
                 '    """Read the url, and again after a dropped connection."""\n'
                 '    tries = 0\n'
                 '    while True:\n'
                 '        try:\n'
                 '            return read(url)\n'
                 '        except OSError:\n'
                 '            tries += 1\n'
                 '            if tries > 3:\n'
                 '                raise\n\n\n'
                 'def read(url):\n'
                 '    return {"url": url, "total": 1}\n')
TOTAL = ('from store import fetch_rates\n\n\n'
         'def total(url):\n'
         '    """The total at the url."""\n'
         '    return fetch_rates(url)["total"]\n')


def test_the_caller_of_a_function_that_became_a_retry_loop_is_not_asked_about_a_none(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "use.py": TOTAL},
                                {"store.py": STORE_RETRIED})
    model = Reader({})
    assert gate_run(repo, throwaway_root(tmp_path), sha_range, model=model) == 0
    assert not model.asked(CALLER), "a retry loop never falls off its end: no None to ask about"
