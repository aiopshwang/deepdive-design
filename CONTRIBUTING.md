# Contributing

Thanks for looking. The most useful things you can send:

- **A gallery that changed.** Galleries move their pages around. If `scout` finds no cards on a listing, or `detail` picks the wrong link for a site, open an issue with the gallery URL and the command's output.
- **A site that `capture` or `lift` reads wrong.** Include the URL, the `@number` from `outline.txt`, and what you expected the lifted section to contain.
- **Drafts you would push back on.** If the agent followed the skill and the drafts still look alike, ignore your brief, or break at phone width, tell us what you asked for and what you got. Remove anything private first.

## Change the skill

- The procedure lives in `skills/design/SKILL.md` and `skills/design/references/`. The tools live in `skills/design/scripts/`.
- `skills/design/scripts/ledger.py` is deepdive's ledger tool, shipped as an identical copy. Change it in [deepdive](https://github.com/aiopshwang/deepdive-skill) first.
- Tests check that the skill's text and the tools agree: command names, options and the lines the tools print. If you change wording a test quotes, change the test with it.
- When you fix a gallery, add a test page in `tests/test_real_galleries.py` that keeps the shape of the live page, and update `references/galleries.md`.

## Run the tests

```
python3 -m unittest discover -s tests
```

Standard library only, Python 3.9 or later. The tests use a local bench (`bench/`) and a stand-in for the browser, so they need neither the network nor Chrome.

To check the plugin manifests, if you have Claude Code:

```
claude plugin validate .
```

## Regenerate the README pictures

```
python3 assets/make_assets.py
```

It shoots the outputs in `examples/` with a headless Chrome and lays them out. Every screen in the pictures is a real output of the skill.
