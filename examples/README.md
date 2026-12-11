# Examples · 예시

One real run of the skill, start to finish, on 11 December 2026. The brief: a landing page for a made-up product, **Murmur** (AI meeting notes), as three drafts that each stand on a different reference, then a seed-pitch deck with a talk script. Open the HTML files in a browser, or see them live at **https://aiopshwang.github.io/deepdive-design/**.

스킬을 처음부터 끝까지 한 번 실제로 돌린 결과입니다(2026-12-11). 가상의 제품 **Murmur**(AI 회의록)의 랜딩 페이지 시안 셋과, 대본이 딸린 시드 투자 발표 자료입니다. HTML 파일을 브라우저로 열거나 위 주소에서 바로 볼 수 있습니다.

## What the run looked at

| Step | What happened |
|---|---|
| Scout | 9 listing pages on 4 galleries (Land-book, Lapa Ninja, Slides.Wiki, PPTNest): 177 candidate cards |
| Detail | 15 candidates opened at full size: 8 landing pages, 7 decks and slides |
| Capture | the HTML and every stylesheet of 3 sites: [town.com](https://www.town.com/), [polar.sh](https://polar.sh/), [zero.inc](https://zero.inc/) |
| Measure | 6 slides measured for colour and margins. PPTNest publishes slides at about 800 px, so the tool counts them as pictures, not code |
| Ledger | 27 sources, 58 quotes, every one matching its original |

## Three landing-page drafts

| Draft | Built on | Declarations found in the reference's code |
|---|---|---|
| [A](murmur/a/) | **Town**: boxed nav, centred serif hero, warm milk palette, the meeting note itself as the hero picture | 243 of 253 (96%) |
| [B](murmur/b/) | **Polar**: black page, two-tone headline, three overlapping app panels with a decision chart | 191 of 224 (85%) |
| [C](murmur/c/) | **Zero**: heavy maroon type, a meeting record with an assistant panel over a dotted gradient, a follow-up table | 490 of 570 (86%) |

Across the three drafts, 924 of 1,047 CSS declarations also appear in the references' code (88%), and `trace` found no two drafts alike. Every section carries `data-ref` and every rule `/* @ref R0x */` or `/* @ref mine */`, so any value can be checked against where it came from.

## Seed-pitch deck

- [`deck.html`](murmur/deck/deck.html): 9 slides in one file that works offline. → to advance, **S** for the presenter view, `?script` for the rehearsal page, `?print` for PDF.
- [`script.md`](murmur/deck/script.md): the talk, slide by slide, with times: 6 min 51 s for a 7-minute slot.
- [`outline.md`](murmur/deck/outline.md): the storyline and the reference behind each slide.

| Slide | Layout from |
|---|---|
| Cover | Snap's consumer report cover (PPTNest): stacked oversized title, details beside the last line |
| Problem | Flexport's logistics report (PPTNest): a pill label and one statement |
| Why it happens | Figma's *State of the Designer* (PPTNest): two columns and a pull line |
| Product | Zero's product screens (zero.inc code) |
| Why now | ARK Invest's *Big Ideas* cover (PPTNest): header, rule, tile grid |
| Traction | Figma's *State of the Designer* (PPTNest): three columns and a stat stack |
| Ask | tag.'s *Spenny* report (PPTNest): one oversized line on blue |

The brand and type of the whole deck come from Zero's code. `deck check --measure` found no overflow, no text under 24 px and no slide over the text budget. `trace` counts 160 of 222 declarations in the references' code (72%).

## Made up · 지어낸 것

Murmur, its customers (Halden, Quorra, Lumenfold and the rest), its team and every number are invented for this example. The references are public sites and slides; their code and pictures stay out of this repository, and only what the skill made is here.

Murmur 와 그 고객사 · 팀 · 숫자는 모두 이 예시를 위해 지어낸 것입니다. 참고한 사이트와 슬라이드의 코드 · 그림은 이 저장소에 싣지 않았고, 스킬이 만든 결과물만 있습니다.
