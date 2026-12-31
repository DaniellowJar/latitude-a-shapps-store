# Dan's A-Shapps launcher

A small store-style launcher for "A-Shapps": apps that run in the browser, so
nothing has to be signed or sideloaded.

```bash
npm run setup   # fetch the apps in the built-in catalog
npm start       # http://127.0.0.1:8095/
```

Needs Node 18+ and git. The server listens on this computer only.

## Apps

- **Dolphin**: [wasm-dolphin](https://github.com/dougchansan/wasm-dolphin) by
  Douglas Whittingham, based on [Dolphin](https://github.com/dolphin-emu/dolphin)
  (GPL-2.0-or-later). Fetched at setup, not stored in this repository. Needs
  desktop Chrome. No games are included.

## Sources

A source is a JSON file shaped like `public/apps.json`, served with CORS. Add its
URL under Sources. Apps from added sources are links only; they are never
downloaded or run by `setup`.

## Not done yet

- Phone use: the server is local only, and Dolphin has only been tried on a desktop.
