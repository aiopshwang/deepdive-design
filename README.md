# deepdive-design — 참고처를 깊게 보고, 그 코드로 짓는 웹 · 발표 디자인 스킬

Claude Code 와 Codex 에서 쓰는 [에이전트 스킬](https://agentskills.io)입니다. 에이전트가 웹디자이너 · 발표 디자이너로 일하게 합니다: 사용자가 원하는 느낌을 읽고, 레퍼런스 갤러리를 깊게 뒤져 맞는 참고처를 고르고, **원래 크기로 보고**, 고른 참고처의 **실제 HTML · CSS 에서 배치와 부품을 뜯어** 시안을 짓고, 시안이 참고처의 코드에서 왔는지 도구로 맞댄 뒤, 웹 퍼블리싱이나 **HTML 발표 자료와 발표 스크립트**로 마무리합니다.

[deepdive](https://github.com/aiopshwang/deepdive-skill) 의 절차(깊이 점검 · 먼저 말하기 · 실물 · 읽은 곳 · 다른 눈 · 영수증)와 장부 도구 위에서 돕니다. 스킬의 이름은 `design` 입니다.

```text
시안의 뿌리: 시안 3 · 큰 부분 21 — 참고처에서 19 · 내가 지음 2 · 표시 없음 0 | 선언 448 가운데 참고처의 코드에 있는 것 444 (99%)
            — 배치 240/242 · 글자 110/110 · 색 41/41 · 모양 32/34 · 움직임 3/3 · 변수 18/18 | 참고처의 한 요소에 함께 있는 규칙 68 / 69
            | 뼈대 닮음 평균 0.93 | 쓴 참고처 3 — 코드를 연 것 3 · 원래 크기 그림이 있는 것 3 · 원래 크기로 본 기록이 있는 것 0 | 서로 닮은 시안 0쌍
```

이 줄은 에이전트가 쓴 것이 아닙니다. `design.py trace` 가 시안의 CSS 선언 하나하나를 받아 둔 참고처의 코드와 맞대 센 것입니다. 위의 줄은 시험장에서 Sonnet 이 이 스킬을 따라 「도자기 공방 홈페이지 시안 3개」를 만든 실제 판의 것입니다(한 판, 8분 · 도구 41번). 그 판은 그림을 열 수 없는 자리에서 돌아, 스킬의 핵심 걸음인 「원래 크기로 보고 고르기」를 해내지 못했습니다. 도구는 「원래 크기로 본 기록 0」을 그대로 세어 세 참고처를 모두 걸었습니다. 그러니 이 줄은 「코드에서 가져왔는가」의 증거이지, 웹 쪽의 「잘 보고 골랐는가」의 증거는 아닙니다.

## 무엇이 문제인가

참고 사이트에서 찾아 시안을 내 달라고 하면, 에이전트는 갤러리의 작은 카드만 보고 고르고, 고른 곳의 코드는 열지 않은 채 색과 글꼴을 눈대중으로 뽑고, 같은 배치에 색만 바꾼 시안 셋을 내고, 카드를 보고도 「원래 크기로 봤다」고 씁니다. 저희가 실제로 겪은 일입니다(deepdive 의 재생 기록, 건 1). 그때의 바로잡음이 이 스킬의 규칙이 됐습니다.

- 디자인을 직접 크게 보고, 그 디자인의 코드까지 쓰라는 바로잡음 → 카드는 훑음, 원래 크기 그림을 열어 본 기록(`seen`)이 있는 것만 「봤다」. 고른 참고처는 `capture` 로 코드까지 받고 `lift` 로 구획을 뜯는다.
- 고르는 단계에서는 디자인을 보고 고르라는 바로잡음 → 고르는 단계에서 라이선스로 거르지 않는다. 실을 때는 참고처의 사진 · 로고 · 글 · 글꼴 파일을 싣지 않는다.
- 블라인드 채점이 짚은 것: 값만이 아니라 배치와 부품을, 시안끼리 다른 배치를 → `trace` 가 건다.

## 어떻게 도는가

| 걸음 | 에이전트가 하는 일 | 도구 |
|---|---|---|
| 0. 자리와 길 | 갤러리 11곳 · 브라우저 · 그림 도구가 되는지 보고, 막힌 것은 맨 앞에 말한다 | `doctor` · `start` |
| 1. 브리프 | 요청의 센 뜻을 읽고(알아서 잘, 딱 깔끔하고 센스 있게), 고르는 기준을 보기 전에 적는다. 사용자의 것(기존 사이트 · 브랜드)과 취향 기록을 먼저 본다 | `brief.md` · `.design/taste.md` |
| 2. 훑기 | 갤러리 세 곳 이상, 두 쪽 이상에서 후보 열두 개 이상 | `scout` |
| 3. 크게 보기 | 후보의 원래 크기 그림을 한 화면씩 모두 연다 | `detail` · `tiles` · `measure` |
| 4. 안쪽 | 고른 참고처의 HTML 과 모든 스타일시트를 받아 값과 배치 지도를 뽑는다 | `capture` · `shoot` |
| 5. 뜯기 | 구획을 그 구획을 꾸미는 CSS 전부(@media · 변수 · 물려받는 것)와 함께 | `outline` · `lift` |
| 6. 시안 | 시안 셋, 주된 배치를 서로 다른 참고처에서. 뿌리를 `data-ref` 와 `/* @ref */` 로 표시 | — |
| 7. 맞대기 | 선언마다 참고처의 코드와 맞대고, 값만 가져온 시안 · 닮은 시안 · 원래 크기로 안 본 참고처를 건다 | `trace` |
| 8. 비교판 | 시안 셋을 데스크톱 · 휴대폰 폭으로 나란히 | `board` |
| 9. 마무리 | 웹 퍼블리싱(점검까지) 또는 HTML 발표 자료 · 발표 스크립트(시간까지) | `audit` · `deck` |
| 10–11. 확인 · 보고 | 다른 눈의 확인, 장부 · 뿌리 · 점검의 수 줄과 영수증 | `check` |

절차의 본문은 [skills/design/SKILL.md](skills/design/SKILL.md) 에 있습니다. 갤러리마다 쓰는 법은 [references/galleries.md](skills/design/references/galleries.md), 퍼블리싱은 [web.md](skills/design/references/web.md), 발표 자료는 [deck.md](skills/design/references/deck.md) 에 있습니다.

### HTML 발표 자료

`design.py deck new` 가 엔진이 든 HTML 한 파일을 만듭니다. 두 번 눌러 열리고 인터넷 없이 돕니다. → 넘김 · 한 걸음씩 나타내기 · S 발표자 화면(이 장 · 다음 장 · 스크립트 · 계획 대비 시간) · O 한눈 보기 · `?script` 연습용 스크립트 쪽 · `?print` 인쇄(PDF). 발표 스크립트는 장마다 `<aside class="notes">` 에 말하듯이 쓰고, `deck script` 가 장마다의 시간과 누적 시간이 붙은 `script.md` 를 냅니다.

## 까는 법

### Claude Code — 플러그인으로

```
/plugin marketplace add aiopshwang/deepdive-design
/plugin install design@deepdive-design
```

### Codex — 플러그인으로

```
codex plugin marketplace add aiopshwang/deepdive-design
codex plugin add design@deepdive-design
```

Codex 의 기본 울타리(workspace-write)는 네트워크를 막는 경우가 많습니다. 갤러리를 열려면 네트워크를 연 세션에서 씁니다(예: `codex -c sandbox_workspace_write.network_access=true`. 설정 이름은 Codex 의 판에 따라 다를 수 있습니다). `design.py doctor` 가 갤러리마다 닿는지 알려 줍니다.

### 두 도구 모두 — 까는 스크립트로

```
python3 install.py            # ~/.claude/skills/design 과 ~/.codex/skills/design 에 링크로
python3 install.py --check    # 자리마다 이 스킬과 deepdive 가 있는지
python3 install.py --project <프로젝트 폴더>   # 그 프로젝트에만
python3 install.py --uninstall
```

다른 설정 폴더를 쓰는 세션은 `CLAUDE_CONFIG_DIR=<그 폴더> python3 install.py` 로 따로 깝니다. [deepdive](https://github.com/aiopshwang/deepdive-skill) 도 함께 까시면 요청마다 깊이 점검이 켜집니다(deepdive-skill 을 받은 폴더에서 `python3 install.py --lang ko --hook`).

## 쓰는 법

평소처럼 시키면 됩니다.

- 「우리 공방 홈페이지 시안 몇 개 레퍼런스 찾아서 뽑아 줘. 따뜻한 느낌으로」
- 「이 시안 B 로 퍼블리싱까지 해 줘」
- 「투자자 대상 10분 발표 자료랑 스크립트 만들어 줘」

필요한 것: 파이썬 3.9 이상(표준 라이브러리만), 갤러리에 닿는 네트워크, 화면을 찍으려면 Chrome · Chromium · Edge · Brave 가운데 하나.

## 지금 상태: 확인한 것과 못 한 것

v0.1.1 입니다. 0.1.0 은 갤러리 11곳이 모두 막힌 곳에서 지어 지어낸 시험장에서만 돌았고, 0.1.1 은 그 뒤 네트워크가 열린 맥에서 도구를 실제 갤러리에 돌려 나온 결함을 고친 판입니다([CHANGELOG](CHANGELOG.md)).

### 확인한 것

- **시험 76개 통과**(파이썬 3.14, macOS): CSS 해석 · 값 맞추기 · DOM · 시험장에서 갤러리 → 상세 → 코드 받기 → 뜯기 → 맞대기 → 비교판 → 장부 · 본 기록 · 발표 자료 · 퍼블리싱 점검 · 그림 재기 · 설치 · 스킬 글과 명령의 일치. 0.1.1 에서 더한 시험은 실제 갤러리 쪽의 꼴(광고 배지 · 비슷한 도구 · 단추 뒤의 사양 · 문서 링크 · 스크립트가 여는 카드)을 본떴다.
- **실제 갤러리 11곳에 도구를 직접 돌림**(2026-12-11, 사람이 명령을 하나씩 친 판): 9곳이 열렸다. `scout` 으로 Land-book · Lapa Ninja · Design Bookmark · Mobbin · PPTNest · SlideStart · Slides.Wiki 에서 카드를 모았고(Pitch 는 브라우저로 그린 DOM 에서), `detail` 이 고친 뒤에는 웹 갤러리 다섯 곳의 실제 사이트(coframe.com · notion.com · fabiantjoeaon.com · mimosaagency.com · tailark.com 등)를 맞게 고르고 Slides.Wiki 의 Markdown 사양을 받는다. `capture` · `outline` · `lift` 는 Next.js(CSS 모듈) · Astro · Tailwind 로 지은 실제 사이트 네 곳에서 돌았다.
- **실제 Chrome 으로 찍기**: 실제 사이트 · 뜯은 조각의 미리보기 · 스크립트가 그리는 목록의 DOM 을 Chrome 으로 찍고 떴다.
- 실제 프레임워크 CSS(Bootstrap 5.3.3, 28만 자)를 읽어 압축본과 보통본이 같은 선언을 내는 것.
- 시험장에서 Sonnet 이 이 스킬만 쥐고 돈 두 판: 웹 시안(8분 · 도구 41번, 시안 셋의 선언 448 가운데 444 가 참고처의 코드에 있고 서로 닮은 시안 0쌍, 없어진 사이트를 본 척하지 않음)과 투자 덱(8분 39초 · 도구 70번, 8장 · 장마다 스크립트 · 말하는 시간 5분 2초 · 슬라이드 그림 17장을 열어 본 기록). 웹 판은 그림을 한 장도 열지 못해 「원래 크기로 보고 고르기」는 덱 판에서만 확인됐다. 웹 판의 시안 B 는 영문 자간을 한글 큰 제목에 그대로 썼고 시안 C 는 메뉴 글자가 로고에 붙었으며, 덱 판의 한 장은 「15%」 뒤의 조사가 다음 줄로 떨어졌다(규칙을 스킬에 더함).
- 발표 엔진 · 연습용 스크립트 쪽 · 시안 비교판이 실제 브라우저에서 그려지는 것. `claude plugin validate` 통과(Claude Code 2.1.325) · Codex CLI 0.153.4 가 장터를 받아들이고 플러그인을 깖.

### 아직 확인하지 못한 것 · 알려진 한계

- **실제 갤러리에서 에이전트가 스킬을 따라 처음부터 끝까지 도는 판.** 실제 갤러리에서는 도구를 사람이 하나씩 돌렸을 뿐, 에이전트가 브리프부터 시안 · 보고까지 돈 판은 아직 없다. 스킬이 없는 에이전트와 견준 판도 없다.
- **막힌 갤러리:** Deck.Gallery 는 HTTP 403, Siteinspire 는 HTTP 429 로 답했다. 브라우저 도구로 연 DOM 을 넘기거나 사용자가 주소 · 화면을 준다.
- **원래 크기 그림:** Lapa Ninja 는 CDN 이 전체 쪽 그림을 막아 썸네일만 받힌다(실제 사이트를 찍어서 본다). PPTNest 의 슬라이드 그림은 960px 이라 1000px 기준에 못 미쳐 「작다」로 나오고, `trace` 가 「원래 크기로 본 기록 없음」으로 걸 수 있다.
- **뜯은 조각의 크기와 모양:** 큰 사이트는 구획 하나의 CSS 가 매우 크다(Notion 의 한 구획이 186KB · 선언 2,704). 그림 · 영상이 바탕인 구획은 미리보기에서 형체가 거의 사라진다.
- `claude plugin eval` 로 시험 문제를 끝까지 돌리기 · 영어판.

## 리포에 든 것

| 자리 | 무엇 |
|---|---|
| [`skills/design/`](skills/design/) | 스킬: `SKILL.md` · `references/`(갤러리 · 퍼블리싱 · 발표 자료 · 확인하는 눈 · 도구) · `scripts/design.py` 와 `designkit/` · `scripts/ledger.py`(deepdive 와 같은 파일) · `assets/`(발표 엔진 · 갤러리 목록) · `agents/openai.yaml`(Codex) |
| [`bench/`](bench/) | 시험장: 지어낸 갤러리(목록 두 쪽 · 갈래 · 상세 · 스크립트가 그리는 목록 · 덱 셋과 사양)와 실제처럼 지은 참고 사이트 다섯 곳(여러 스타일시트 · 압축 CSS · 유틸리티 CSS · @import · CSS-in-JS) |
| [`tests/`](tests/) | `python3 -m unittest discover -s tests` |
| [`evals/`](evals/) | `claude plugin eval` 꼴의 시험 문제 셋 |
| [`install.py`](install.py) | 깔기 · 걷기 · `--check` |

## 라이선스

[MIT](LICENSE)
