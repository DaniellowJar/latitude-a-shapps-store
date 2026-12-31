# Latitude A-Shapps Store

A small store for "A-Shapps": apps that need no sideloading. One Python file.

## Install

In [a-Shell](https://apps.apple.com/app/id1473805438) on the iPhone, or in a Mac terminal:

```
curl -fsSL https://raw.githubusercontent.com/DaniellowJar/latitude-a-shapps-store/main/store.py | python3
```

Later: `python3 store.py` (in a-Shell: `python3 ~/Documents/store.py`).

## Latitude A-Shapps Repository

[`repository.json`](repository.json), built into the store:

- **YT From A-shell**: [the YouTube client](https://github.com/DaniellowJar/YT-From-A-shell), for a-Shell.
- **Dolphin (GameCube and Wii)**:
  [wasm-dolphin](https://github.com/dougchansan/wasm-dolphin), GPL-2.0-or-later,
  for desktop Chrome. Downloaded from its author when you install it. No games.

## Your own sources

Add the address of an AltStore-style JSON file under Sources. The store installs
apps whose `downloadURL` ends in:

| Ending | Kind |
|---|---|
| `.py` | a script, run with Python |
| `.zip` | a web app with an `index.html` |

`.ipa` apps are listed but cannot be installed: iOS needs them signed.

A script you install can do anything your Python can. Add only sources you trust.

## Status

Tried on a Mac. Not yet tried in a-Shell on an iPhone.
