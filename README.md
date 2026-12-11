<p align="center">
  <img src="assets/banner.svg" alt="deepdive-design: real references, seen at full size. Drafts built from their actual code." width="100%">
</p>

<p align="center">
  <b>English</b> · <a href="README.ko.md">한국어</a>
</p>

<p align="center">
  <a href="https://github.com/aiopshwang/deepdive-design/actions/workflows/tests.yml"><img src="https://github.com/aiopshwang/deepdive-design/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <a href="https://github.com/aiopshwang/deepdive-design/releases"><img src="https://img.shields.io/github/v/release/aiopshwang/deepdive-design?color=f59e0b" alt="release"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B%20·%20stdlib%20only-3776ab" alt="Python 3.9+, standard library only">
  <img src="https://img.shields.io/badge/Claude%20Code-plugin%20%2B%20skill-d97757" alt="Claude Code plugin and skill">
  <img src="https://img.shields.io/badge/Codex-plugin%20%2B%20skill-111111" alt="Codex plugin and skill">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://aiopshwang.github.io/deepdive-design/"><b>Live examples</b></a> ·
  <a href="#install">Install</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#the-html-deck">HTML deck</a> ·
  <a href="#faq">FAQ</a>
</p>

# deepdive-design — design from real references, for Claude Code and Codex

**Say _"find some references and give me a few homepage options."_ Get three drafts whose layouts come from real sites' HTML and CSS, then a finished web page or an HTML presentation with a timed talk script.**

deepdive-design is an [Agent Skill](https://agentskills.io) and plugin for **Claude Code** and **OpenAI Codex** that turns your agent into a web and presentation designer who actually does the homework. It scouts the reference galleries designers use, opens the candidates at full size, downloads the chosen sites' code, and builds each draft from the layout and components it found there.

<p align="center">
  <img src="assets/drafts.jpg" alt="Three landing-page drafts for Murmur, an AI meeting-notes app, each built on a different real site" width="100%">
</p>
<p align="center"><sub>One real run against Land-book and Lapa Ninja: 110 candidates, three sites' code captured, three drafts for Murmur, a made-up AI meeting-notes app. A stands on <b>Town</b>'s code, B on <b>Polar</b>'s, C on <b>Zero</b>'s, and 924 of their 1,047 CSS declarations are found in that code. <a href="https://aiopshwang.github.io/deepdive-design/">Open them live</a> · <a href="examples/">source and the full run</a></sub></p>

## Highlights

- 🔎 **Scouts the galleries designers use.** Land-book, Lapa Ninja, Siteinspire, Refero, Mobbin and Design Bookmark for the web; Deck.Gallery, Pitch, PPTNest, SlideStart and Slides.Wiki for decks. Or the links you paste.
- 🖼️ **Looks at full size, not thumbnails.** It downloads the full screenshots, cuts tall pages into screens, and keeps a log of what it saw in each one.
- 🧬 **Opens the code.** It captures a site's HTML and every stylesheet, extracts the design tokens and a layout map, and lifts a whole section with every rule that styles it: media queries, variables, inherited fonts, `@font-face` and `@keyframes`.
- 🎨 **Three drafts, three layouts.** Each draft's main layout comes from a different reference, never one layout in three colourways. Every part is tagged with where it came from.
- 🧾 **Receipts instead of adjectives.** `trace` matches each draft's CSS, declaration by declaration, against the references' code, and flags values-only drafts, look-alike drafts and references nobody opened.
- 🌐 **Ships the page.** Semantic, responsive, accessible HTML and CSS, checked by `audit`, which also flags anything that still loads from a reference's servers.
- 🎤 **Builds the deck and the talk.** One HTML file that works offline, with a presenter view, an overview, a rehearsal page and print-to-PDF. Every slide carries its script, and the whole talk is timed.
- 🪶 **Light.** Python 3.9+ standard library only. Chrome is used for screenshots when it is there.

## Install

### Claude Code

```
/plugin install design --marketplace aiopshwang/deepdive-design
```

On older versions: `/plugin marketplace add aiopshwang/deepdive-design`, then `/plugin install design@deepdive-design`.

### Codex

```
codex plugin marketplace add aiopshwang/deepdive-design
codex plugin add design@deepdive-design
```

Galleries need the network. In Codex's `workspace-write` sandbox, turn it on for the session, for example `codex -c sandbox_workspace_write.network_access=true`.

### Either tool, with the installer

```
git clone https://github.com/aiopshwang/deepdive-design
python3 deepdive-design/install.py
```

It links the skill into `~/.claude/skills` and `~/.codex/skills`. `--project <dir>` installs it into one project, `--check` shows what is where, and `--uninstall` removes exactly what it added.

**Check the setup:** `python3 deepdive-design/skills/design/scripts/design.py doctor` lists which galleries answer, which browser it will use for screenshots, and whether deepdive is installed alongside.

## Use

Just ask. The skill picks up design and presentation requests on its own.

| You say | You get |
|---|---|
| "Find references and give me three landing-page drafts for our meeting-notes app." | Three drafts with different layouts, a comparison board, and receipts for every reference used |
| "Here's our current site and two sites I like: … Give me options." | Your site captured first as the base, then drafts built from the two references |
| "Take draft B to a real page." | A responsive, accessible page in `site/`, checked by `audit` |
| "A 10-minute investor deck with a script." | `deck.html` with the script on every slide, `script.md` with per-slide times |

Everything lands in your project:

```
design/<name>/
  drafts/a/index.html · b/ · c/      each draft, with notes.md: what came from which reference, what is new
  board.html                         the drafts side by side, desktop and phone width
  site/                              the published page
  deck/deck.html · script.md         the presentation and the talk
.deepdive/<date>-<name>/             the ledger: every gallery page, screenshot and stylesheet that was opened
```

## See it

### A pitch deck with a talk script

<p align="center">
  <img src="assets/slides.jpg" alt="Six of the nine slides of the Murmur seed pitch deck" width="100%">
</p>
<p align="center"><sub>Murmur's nine-slide seed pitch with a talk script on every slide: 6 min 51 s of speaking time for a 7-minute slot. The layouts come from real decks found on PPTNest (Snap, Flexport, Figma, ARK Invest, tag.) and measured by the tool; the brand and type come from Zero's code. <a href="https://aiopshwang.github.io/deepdive-design/examples/murmur/deck/deck.html">Open the deck</a> (→ to advance, S for the presenter view)</sub></p>

<p align="center">
  <img src="assets/presenter.jpg" alt="Presenter view with the current slide, the next slide, the script and the clock" width="88%">
</p>
<p align="center"><sub>Press <b>S</b> for the presenter view: this slide, the next one, the script, and the clock against the plan.</sub></p>

### The receipt

Every report ends with a line the agent does not write. `design.py trace` counts it from the drafts and the references' saved code:

```text
Roots: drafts 3 · major parts 24 — from references 18 · mine 6 · untagged 0 | of 1,047 declarations, 924 are in the references' code (88%)
     — layout 443/524 · type 194/212 · colour 144/155 · shape 113/119 · motion 0/1 · variables 29/35
     | rules that sit together on one reference element 32/168 | skeleton match 0.69
     | references used 3 — code opened 3 · seen at full size 3 | look-alike drafts 0
```

<sub>From the run that made the three drafts above, against the real galleries on 11 December 2026; shown with English labels. The whole run, gallery by gallery, is in <a href="examples/">examples/</a>.</sub>

## How it works

<p align="center">
  <img src="assets/how-it-works.svg" alt="How deepdive-design works: brief, scout, full size, capture, lift, drafts, trace, finish" width="100%">
</p>

| Step | What happens | Tool |
|---|---|---|
| **1. Brief** | Reads what you mean ("warm" becomes off-white, a serif title, tactile photos, round corners), opens your own site and brand first, and writes the criteria before looking at anything | `start` |
| **2. Scout** | Three or more galleries, two or more pages each, twelve or more candidates; cuts them to four to eight against the criteria | `scout` |
| **3. Full size** | Downloads the full screenshots, cuts them into screens and opens every one; logs what it saw in each | `detail` · `seen` · `measure` |
| **4. Capture** | Downloads the chosen sites' HTML and every stylesheet, then writes the tokens (colours, type, spacing, grids, motion) and a layout map of every element | `capture` · `shoot` |
| **5. Lift** | Takes whole sections with every rule that styles them, plus a preview page | `outline` · `lift` |
| **6. Drafts** | Three drafts, each on a different reference's layout, with your content and typography tuned for Korean; every part tagged with its source | — |
| **7. Trace** | Matches the drafts against the references' code, then shoots them at 1440 and 390 px and fixes what breaks | `trace` · `shoot` · `board` |
| **8. Finish** | A published page checked by `audit`, or an HTML deck with a timed script checked by `deck check` | `audit` · `deck` |

A second agent that did not see the work then re-opens the claims the result rests on, and the report ends with what was seen, what was not, and what was made up.

## The HTML deck

`design.py deck new` writes a single HTML file with the engine inside. Double-click it; it runs offline.

| Key or address | What it does |
|---|---|
| → · Space · PageDown / ← · PageUp | Next and previous, step by step through builds |
| **S** | Presenter window: this slide, the next one, the script, the clock against the plan |
| **O** | Overview of every slide |
| **F** · **B** · **T** | Fullscreen · blank screen · reset the clock |
| `deck.html#7` | Open at slide 7 |
| `?script` | The talk as a page, for rehearsing |
| `?print` | Every slide on its own page, for PDF |

`deck script` writes `script.md` with the time of every slide and the running total. `deck check` flags slides without a script, slides with too much text, a talk more than 10% off its target, and (with a browser) text that overflows or is too small.

## Commands

All tools are one script, `python3 skills/design/scripts/design.py <command>`, standard library only.

<details>
<summary>All 16 commands</summary>

| Command | What it does |
|---|---|
| `doctor` | Checks which galleries answer, the browser, the image tools and deepdive |
| `start <name> --kind web\|deck` | Creates the ledger, the brief and the output folders |
| `scout <ledger> <gallery URL…>` | Reads gallery listings, two pages or more, into numbered candidates; reads the data that script-drawn galleries embed |
| `detail <ledger> C03 C07…` | Opens candidates' detail pages: full-size screenshots, the live site, design-spec files |
| `capture <ledger> <URL…>` | Downloads a site's HTML and every stylesheet; writes `tokens.md` and the layout map `outline.txt` |
| `outline` · `lift <ledger> R02 @45` | Shows the layout map; lifts one section with the CSS that styles it |
| `shoot <URL\|file\|R02>` | Full-page screenshots at 1440 and 390 px; `--dom` saves the page after scripts ran |
| `tiles` · `measure` | Cuts tall screenshots into screens; measures background, margins, colours and bands of an image-only reference |
| `seen <ledger> <image…> --what "…"` | Logs that an image was opened at full size and what was in it |
| `trace <ledger> <drafts…>` | Matches drafts against the references' code and writes the roots into the ledger |
| `board <ledger>` | The comparison board: every draft at desktop and phone width, with its notes |
| `deck new\|engine\|check\|script\|pdf` | Scaffolds, checks, scripts and prints the HTML deck |
| `audit <page…>` | Pre-publish check: head, titles, images, unnamed buttons, missing files, outside servers, contrast |
| `check <ledger>` | Counts everything for the final report |

</details>

## Galleries

| Gallery | For | What the skill takes from it |
|---|---|---|
| [Land-book](https://land-book.com/) | Landing pages, websites | Full-page screenshots and the live site |
| [Lapa Ninja](https://www.lapa.ninja/) | Landing pages by category | Examples and the live site |
| [Siteinspire](https://www.siteinspire.com/) | Editorial, typographic, portfolio | The live site |
| [Refero](https://refero.design/) | Shipped product screens | Screens, fonts and colours |
| [Mobbin](https://mobbin.com/explore/web) | Web app screens and flows | Full-size screens |
| [Design Bookmark](https://designbookmark.com/) | UI kits and component libraries | The tool's own site and code |
| [Deck.Gallery](https://www.deck.gallery/) | Real startup pitch decks | Slide images |
| [Pitch](https://pitch.com/presentations) | Presentation templates | Slide order and previews |
| [PPTNest](https://www.pptnest.com/) | Slides by slide type | Slides with design notes |
| [SlideStart](https://www.slidestart.com/slides) | Consulting slides | Full-size slides |
| [Slides.Wiki](https://slides.wiki/) | Fortune 100 investor decks | A Markdown design spec for each deck |

How to use each one is in [references/galleries.md](skills/design/references/galleries.md). You can point the skill at your own list too.

## Better with deepdive

deepdive-design is built on [deepdive](https://github.com/aiopshwang/deepdive-skill), the anti-skim skill: say what you will open before you start, open the real thing, tie every point to where it was read, have a second pair of eyes check, end with receipts. It ships deepdive's ledger tool, so it runs on its own; install deepdive as well to get the depth check on every request.

## FAQ

**Does it just copy other people's websites?**
It studies references the way a designer does, by opening their code, and it builds from the layout and the components it finds there. The content is always yours: it never ships a reference's photos, logos, text or font files, and `audit` flags anything that still loads from a reference's servers.

**Do I need a browser?**
No. With Chrome, Chromium, Edge or Brave installed it also takes real screenshots of reference sites and of its own drafts. Without one it works from the galleries' full-size images.

**Can I give it my own references?**
Yes. Paste links and it opens those first. Give it your current site and it captures that too, and treats your content and brand as fixed.

**Where do the files go? Does anything leave my machine?**
Into your project: drafts under `design/`, everything it downloaded under `.deepdive/`. It only fetches the galleries and sites the work needs, and it sends nothing anywhere.

**How long does a run take?**
In the run above, from the first gallery page to three drafts on the comparison board took about 14 minutes, and the deck with its script about 17 more. The tools' share is small: scouting six listing pages, opening eight candidates and capturing three sites took under three minutes.

## What is in the repository

| Path | What |
|---|---|
| [`skills/design/`](skills/design/) | The skill: `SKILL.md` (written in Korean), references for galleries, publishing, decks and verification, the tools in `scripts/`, the deck engine in `assets/` |
| [`examples/`](examples/) | The drafts and the deck shown above, as the agent made them, with the run that produced them |
| [`bench/`](bench/) | A local test bench: a made-up gallery and five reference sites |
| [`tests/`](tests/) | `python3 -m unittest discover -s tests` |
| [`evals/`](evals/) | Eval cases in `claude plugin eval` format |
| [`install.py`](install.py) | Installer, `--check` and `--uninstall` |

## Contributing

Issues and pull requests are welcome. Most useful: a gallery whose layout changed, a site that `capture` or `lift` reads wrong, or drafts you would push back on. See [CONTRIBUTING.md](CONTRIBUTING.md). Changes are in [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE)
