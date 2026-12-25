"""What `replay.GUARD` is for Python, for Node: the code a proof asks for is the fresh tree's.

A proof stands in the QA root, and in team mode that is a folder of the very checkout the tree was taken from: there
`import '../../src/price.mjs'` is the checkout's file, and so is the package by its own name. An installed plugin that
asks for a package of the repository finds the checkout's too. So a fixed commit was asked, and the code beside it
answered. What Node resolves to a file of the original checkout is the same file of the tree, or is not there.

What stays the original's: `node_modules`, where the packages are, and hidden folders, such as the QA root itself.

A script given to Node before the program, in `NODE_OPTIONS`, which the programs it starts read as well. It needs
`module.registerHooks` (Node 22.15 and 23.5) and does nothing on an older one. Vitest and Jest load the project's code
themselves and do not ask Node, so a test file of the QA root that names the code by its own place still gets the
checkout's there; `{repo}` in the command is the tree everywhere.
"""
from __future__ import annotations

from pathlib import Path

NAME = "fresh_tree.cjs"
GUARD = """// written by verdict-replay: the fresh tree is what runs
'use strict';
const { existsSync } = require('fs');
const { registerHooks } = require('module');
const { delimiter } = require('path');
const { fileURLToPath, pathToFileURL } = require('url');

const folder = (path) => pathToFileURL(path).href.replace(/\\/*$/, '/');
const originals = (process.env.%(original)s || '').split(delimiter).filter(Boolean).map(folder);
const tree = process.env.%(tree)s ? folder(process.env.%(tree)s) : '';

// The place in the tree of a file of the original checkout, or '' for any other.
function moved(url) {
  const from = originals.find((top) => url.startsWith(top));
  const rest = from ? url.slice(from.length) : '';
  return rest && !/(^|\\/)(node_modules|\\.[^/]+)\\//.test(rest) ? tree + rest : '';
}

function there(url) {
  return existsSync(fileURLToPath(url));
}

function resolve(asked, context, next) {
  let found;
  try {
    found = next(asked, context);
  } catch (error) {
    // The original may have lost a file that this commit has.
    const near = /^\\.\\.?\\//.test(asked) && context.parentURL ? moved(new URL(asked, context.parentURL).href) : '';
    if (!near || !there(near)) throw error;
    return next(context.conditions.includes('require') ? fileURLToPath(near) : near, context);
  }
  const url = moved(found.url);
  if (!url) return found;
  if (there(url)) return { ...found, url };
  throw Object.assign(new Error(`Cannot find module '${fileURLToPath(url)}' imported from ${context.parentURL}`),
    { code: 'ERR_MODULE_NOT_FOUND' });
}

if (registerHooks && tree && originals.length) registerHooks({ resolve });
"""


def options(site: Path, names: tuple[str, str], given: str = "") -> str:
    """`NODE_OPTIONS` with the guard before what a proof sets itself. `site`: where it is written. `names`: the
    variables that hold the original checkout and the tree."""
    guard = Path(site) / NAME
    guard.write_text(GUARD % {"original": names[0], "tree": names[1]}, encoding="utf-8")
    return f'--require "{guard.as_posix()}"{f" {given}" if given else ""}'
