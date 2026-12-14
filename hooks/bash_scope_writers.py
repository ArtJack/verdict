"""Commands that write through an option or a rule of their own (K-D-11):
compressors, `sort -o`, `split`, `patch`, archives, `curl` and `wget`, and the
table that sends each command to its check.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

import os

from bash_scope_lex import _getopt
from bash_scope_paths import _is_relative
from bash_scope_tools import TOOL_HANDLERS


# Replace the file they are handed with a compressed (or decompressed) one.
# `gzip src/app.py` was an unknown command: measured, the source file was gone
# and `app.py.gz` stood in its place (K-D-11).
_COMPRESSORS = {"gzip", "gunzip", "bzip2", "bunzip2", "xz", "unxz", "zstd", "unzstd"}
# …unless told to write to stdout, or only to test or list. Keeping the
# original (`-k`) is not on this list: the new file still lands beside it.
_COMPRESSOR_READS = ("-c", "--stdout", "--to-stdout", "-t", "--test", "-l", "--list",
                     "-h", "--help", "-V", "--version", "-L", "--license")


def _check_compressor(head, args, cwd):
    values = {"zstd": "oD", "unzstd": "oD", "xz": "STM", "unxz": "STM"}.get(head, "S")
    options, operands = _getopt(args, values, ("--suffix", "--output-dir-flat",
                                               "--output-dir-mirror"))
    names = {name for name, _value in options}
    if names.intersection(_COMPRESSOR_READS):
        return
    named = [value for name, value in options
             if value and name in ("-o", "--output-dir-flat", "--output-dir-mirror")]
    for path in named:
        yield f"{head} (writes the file it names)", path
    if named and "--rm" not in names:
        return                      # zstd -o: the output is elsewhere and the source stays
    for path in operands:
        if path != "-":
            yield f"{head} (replaces the file in place)", path


def _named_outputs(head, args, shorts, longs, outputs):
    """A file a command names through an option: `sort -o FILE`, `iconv -o FILE`."""
    for name, value in _getopt(args, shorts, longs)[0]:
        if name in outputs and value:
            yield f"{head} {name} (writes the file it names)", value


def _check_sort(head, args, cwd):
    # `sort -o src/app.py src/app.py` overwrites its own input — measured (K-D-11).
    yield from _named_outputs(head, args, "ktSTo",
                              ("--output", "--key", "--field-separator", "--buffer-size",
                               "--temporary-directory", "--parallel", "--batch-size",
                               "--compress-program", "--files0-from", "--random-source",
                               "--sort"), ("-o", "--output"))


def _check_iconv(head, args, cwd):
    yield from _named_outputs(head, args, "fto", ("--from-code", "--to-code", "--output"),
                              ("-o", "--output"))


def _check_split(head, args, cwd):
    """`split FILE PREFIX` writes PREFIXaa, PREFIXab, …; `csplit` writes xx00, xx01, …
    — where they stand, unless told a prefix."""
    if head == "csplit":
        options, _operands = _getopt(args, "fbn", ("--prefix", "--suffix-format", "--digits"))
        values = dict(options)
        yield "csplit (writes its pieces)", (values.get("-f") or values.get("--prefix")
                                             or os.path.join(cwd, "xx"))
    else:
        operands = _getopt(args, "ablCnpt", ("--suffix-length", "--bytes", "--line-bytes",
                                             "--lines", "--number", "--separator",
                                             "--additional-suffix", "--filter"))[1]
        yield "split (writes its pieces)", (operands[1] if len(operands) > 1
                                            else os.path.join(cwd, "x"))


def _check_dos2unix(head, args, cwd):
    options, operands = _getopt(args, "c", ("--convmode",))
    names = {name for name, _value in options}
    if names.intersection(("-O", "--to-stdout", "-i", "--info", "-h", "--help", "-V",
                           "--version")):
        return
    # `-n IN OUT` writes OUT and leaves IN alone; otherwise every file is converted in place.
    paired = bool(names.intersection(("-n", "--newfile")))
    for path in (operands[1::2] if paired else operands):
        yield f"{head} (converts the file in place)", path


def _check_rename(head, args, cwd):
    """Perl's `rename EXPR FILES…` and util-linux's `rename FROM TO FILES…`."""
    options, operands = _getopt(args, "e", ("--expr",))
    names = {name for name, _value in options}
    if names.intersection(("-n", "--nono", "--no-act", "--dry-run", "-h", "--help", "-V",
                           "--version")):
        return
    if not names.intersection(("-e", "--expr")):
        # The expression is not a file. A Perl one has punctuation in it; a
        # plain word is util-linux's FROM, and the word after it is its TO.
        plain = bool(operands) and not any(ch in operands[0] for ch in "/$=;({~ ")
        operands = operands[2 if plain else 1:]
    for path in operands:
        yield "rename", path


def _check_mknod(head, args, cwd):
    operands = _getopt(args, "mZ", ("--mode", "--context"))[1]
    if operands:                    # NAME TYPE MAJOR MINOR: only the first is a path
        yield "mknod", operands[0]


def _check_patch(head, args, cwd):
    """`patch` rewrites the files its input names — where it stands, or under `-d DIR`
    — unless it is told one file, or one output."""
    options, operands = _getopt(args, "pidoDBFVgYzr",
                                ("--strip", "--input", "--directory", "--output", "--ifdef",
                                 "--prefix", "--fuzz", "--version-control", "--get",
                                 "--basename-prefix", "--suffix", "--reject-file"))
    values = dict(options)
    if set(values).intersection(("--dry-run", "-C", "--check", "--help", "-v", "--version")):
        return
    output = values.get("-o") or values.get("--output")
    there = values.get("-d") or values.get("--directory")
    if output:
        yield "patch -o (writes the file it names)", output
    elif operands:
        yield "patch", operands[0] if not there else os.path.join(there, operands[0])
    else:
        yield "patch (rewrites the files its input names)", there or cwd


def _check_unzip(head, args, cwd):
    options, _operands = _getopt(args, "dP")
    names = {name for name, _value in options}
    if names.intersection(("-l", "-t", "-p", "-c", "-v", "-z", "-Z", "-h")):
        return                      # lists, tests, or extracts to stdout
    where = [value for name, value in options if name == "-d" and value]
    yield "unzip (extracts in place)", where[-1] if where else cwd


def _check_zip(head, args, cwd):
    if any(a in ("-sf", "--show-files", "-h", "-h2", "--help", "-L", "--license",
                 "--version") for a in args):
        return
    options, operands = _getopt(args, "bntO", ("--out", "--output-file", "--temp-path"))
    values = dict(options)
    output = values.get("-O") or values.get("--out") or values.get("--output-file")
    if output or operands:
        yield "zip (writes the archive)", output or operands[0]
    if set(values).intersection(("-m", "--move")):
        for path in operands[1:]:
            yield "zip -m (removes what it archived)", path


def _check_7z(head, args, cwd):
    switches = [a for a in args if a.startswith("-")]
    words = [a for a in args if not a.startswith("-")]
    verb = words[0] if words else ""
    if verb in ("x", "e") and "-so" not in switches:
        out = [s[2:] for s in switches if s.startswith("-o") and len(s) > 2]
        yield f"{head} {verb} (extracts in place)", out[-1] if out else cwd
    elif verb in ("a", "u", "d", "rn") and len(words) > 1:
        yield f"{head} {verb} (writes the archive)", words[1]


def _check_cpio(head, args, cwd):
    options, operands = _getopt(args, "FIODHCEMR",
                                ("--file", "--directory", "--format", "--pattern-file",
                                 "--owner", "--rsh-command", "--io-size", "--block-size"))
    values = dict(options)
    names = set(values)
    if names.intersection(("-t", "--list", "--help", "--version")):
        return
    if names.intersection(("-p", "--pass-through")):
        if operands:
            yield "cpio -p (copies into the directory)", operands[-1]
    elif names.intersection(("-i", "--extract")):
        yield "cpio -i (extracts in place)", (values.get("-D") or values.get("--directory")
                                             or cwd)
    elif names.intersection(("-o", "--create")):
        archive = values.get("-F") or values.get("-O") or values.get("--file")
        if archive:
            yield "cpio -o (writes the archive)", archive


def _check_pax(head, args, cwd):
    options, operands = _getopt(args, "fbsopxEGUTB")
    values = dict(options)
    reads, writes = "-r" in values, "-w" in values
    if reads and writes:
        if operands:
            yield "pax -rw (copies into the directory)", operands[-1]
    elif reads:
        yield "pax -r (extracts in place)", cwd
    elif writes and values.get("-f"):
        yield "pax -w (writes the archive)", values["-f"]


def _check_unrar(head, args, cwd):
    words = [a for a in args if not a.startswith("-")]
    if words[:1] and words[0] in ("x", "e"):
        yield f"{head} {words[0]} (extracts in place)", words[-1] if len(words) > 2 else cwd


_CURL_VALUES = ("--output", "--output-dir", "--dump-header", "--cookie-jar", "--trace",
                "--trace-ascii", "--stderr", "--etag-save", "--libcurl", "--data", "--data-raw",
                "--data-binary", "--data-urlencode", "--json", "--header", "--user",
                "--user-agent", "--request", "--url", "--form", "--form-string", "--cookie",
                "--referer", "--max-time", "--connect-timeout", "--retry", "--retry-delay",
                "--retry-max-time", "--proxy", "--cacert", "--cert", "--key", "--write-out",
                "--range", "--upload-file", "--config", "--resolve", "--max-redirs",
                "--limit-rate", "--interface", "--unix-socket", "--oauth2-bearer",
                "--max-filesize", "--proto", "--ciphers", "--connect-to", "--noproxy",
                "--proxy-user", "--speed-limit", "--speed-time", "--capath", "--time-cond",
                "--continue-at", "--aws-sigv4")
_CURL_WRITES = ("-o", "--output", "-D", "--dump-header", "-c", "--cookie-jar", "--trace",
                "--trace-ascii", "--stderr", "--etag-save", "--libcurl")


def _check_curl(head, args, cwd):
    """`curl -o FILE` writes FILE and `curl -O` saves under the URL's own name
    where it stands. A plain `curl URL` prints, and passes."""
    options = _getopt(args, "AbcCdDeEFHKmoPQrtTuUwxXyYz", _CURL_VALUES)[0]
    values = dict(options)
    folder = values.get("--output-dir")
    for name, value in options:
        if name in _CURL_WRITES and value:
            if folder and name in ("-o", "--output") and _is_relative(value):
                value = os.path.join(folder, value)
            yield f"curl {name} (writes the file it names)", value
    if set(values).intersection(("-O", "--remote-name", "--remote-name-all")):
        yield "curl -O (saves into the directory)", folder or cwd


_WGET_VALUES = ("--output-document", "--directory-prefix", "--output-file", "--append-output",
                "--tries", "--timeout", "--wait", "--quota", "--user-agent", "--level",
                "--accept", "--reject", "--domains", "--input-file", "--base", "--header",
                "--user", "--password", "--post-data", "--post-file", "--execute",
                "--limit-rate", "--referer", "--method", "--body-data", "--load-cookies",
                "--save-cookies")


def _check_wget(head, args, cwd):
    """`wget URL` saves the document where it stands — writing is what it does
    by default — unless `-O` names the file or `-P` the directory."""
    values = dict(_getopt(args, "OPoaetTwQUlARDIXiB", _WGET_VALUES)[0])
    if set(values).intersection(("--spider", "-h", "--help", "-V", "--version")):
        return
    for name in ("-o", "--output-file", "-a", "--append-output", "--save-cookies"):
        if values.get(name):
            yield f"wget {name} (writes the file it names)", values[name]
    document = values.get("-O") or values.get("--output-document")
    if document:
        yield "wget -O (writes the document)", document
    else:
        yield "wget (saves into the directory)", (values.get("-P")
                                                  or values.get("--directory-prefix") or cwd)


# Commands that write through an option or a rule of their own, none of which
# the guard read before 0.90.3 (K-D-11). Each handler takes (head, args, cwd).
_HANDLERS = {
    "sort": _check_sort, "iconv": _check_iconv, "split": _check_split,
    "csplit": _check_split, "dos2unix": _check_dos2unix, "unix2dos": _check_dos2unix,
    "mac2unix": _check_dos2unix, "unix2mac": _check_dos2unix, "rename": _check_rename,
    "mknod": _check_mknod, "patch": _check_patch, "unzip": _check_unzip, "zip": _check_zip,
    "7z": _check_7z, "7za": _check_7z, "7zr": _check_7z, "7zz": _check_7z,
    "cpio": _check_cpio, "pax": _check_pax, "unrar": _check_unrar,
    "curl": _check_curl, "wget": _check_wget,
}
for _name in _COMPRESSORS:
    _HANDLERS[_name] = _check_compressor
_HANDLERS.update(TOOL_HANDLERS)     # uniq, openssl, sqlite3, xattr, editors (V-5)
