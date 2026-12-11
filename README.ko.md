<p align="center">
  <img src="assets/banner.ko.svg" alt="deepdive-design: 레퍼런스를 원래 크기로 보고, 그 사이트의 실제 코드로 시안을 짓습니다." width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> · <b>한국어</b>
</p>

<p align="center">
  <a href="https://github.com/aiopshwang/deepdive-design/actions/workflows/tests.yml"><img src="https://github.com/aiopshwang/deepdive-design/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <a href="https://github.com/aiopshwang/deepdive-design/releases"><img src="https://img.shields.io/github/v/release/aiopshwang/deepdive-design?color=f59e0b" alt="release"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B%20·%20stdlib%20only-3776ab" alt="Python 3.9+, 표준 라이브러리만">
  <img src="https://img.shields.io/badge/Claude%20Code-plugin%20%2B%20skill-d97757" alt="Claude Code 플러그인과 스킬">
  <img src="https://img.shields.io/badge/Codex-plugin%20%2B%20skill-111111" alt="Codex 플러그인과 스킬">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT 라이선스"></a>
</p>

<p align="center">
  <a href="https://aiopshwang.github.io/deepdive-design/"><b>결과물 바로 보기</b></a> ·
  <a href="#설치">설치</a> ·
  <a href="#이렇게-돕니다">이렇게 돕니다</a> ·
  <a href="#html-발표-자료">HTML 발표 자료</a> ·
  <a href="#자주-묻는-질문">자주 묻는 질문</a>
</p>

# deepdive-design — 진짜 레퍼런스로 짓는 디자인 스킬, Claude Code · Codex 용

**「레퍼런스 찾아서 홈페이지 시안 몇 개 뽑아 줘」 한마디면, 실제 사이트의 HTML · CSS 에서 배치를 가져온 시안 세 개가 나오고, 이어서 완성된 웹 페이지나 시간까지 맞춘 발표 대본이 붙은 HTML 발표 자료로 마무리됩니다.**

deepdive-design 은 **Claude Code** 와 **OpenAI Codex** 에서 쓰는 [에이전트 스킬](https://agentskills.io)이자 플러그인입니다. 에이전트를 숙제를 제대로 해 오는 웹 · 발표 디자이너로 만듭니다. 디자이너들이 쓰는 레퍼런스 갤러리를 뒤지고, 후보를 원래 크기로 열어 보고, 고른 사이트의 코드를 받아, 거기서 찾은 배치와 컴포넌트로 시안을 하나하나 짓습니다.

<p align="center">
  <img src="assets/drafts.jpg" alt="AI 회의록 앱 Murmur 의 랜딩 페이지 시안 세 개, 시안마다 다른 실제 사이트 위에 지음" width="100%">
</p>
<p align="center"><sub>Land-book 과 Lapa Ninja 를 상대로 실제로 한 번 돌린 결과: 후보 110개, 사이트 세 곳의 코드를 받아 가상의 AI 회의록 앱 Murmur 의 시안 셋을 지었습니다. A 는 <b>Town</b>, B 는 <b>Polar</b>, C 는 <b>Zero</b> 의 코드 위에 섰고, 시안의 CSS 선언 1,047개 가운데 924개가 그 코드에 있습니다. <a href="https://aiopshwang.github.io/deepdive-design/">바로 열어 보기</a> · <a href="examples/">소스와 이 판의 전체 기록</a></sub></p>

## 이런 걸 합니다

- 🔎 **디자이너가 쓰는 갤러리를 뒤집니다.** 웹은 Land-book · Lapa Ninja · Siteinspire · Refero · Mobbin · Design Bookmark, 발표 자료는 Deck.Gallery · Pitch · PPTNest · SlideStart · Slides.Wiki. 직접 준 링크도 됩니다.
- 🖼️ **썸네일이 아니라 원래 크기로 봅니다.** 전체 화면 그림을 받아 긴 페이지는 한 화면씩 자르고, 그림마다 무엇을 봤는지 기록합니다.
- 🧬 **코드를 엽니다.** 사이트의 HTML 과 모든 스타일시트를 받아 디자인 토큰과 배치 지도를 뽑고, 구획 하나를 그 구획을 꾸미는 규칙 전부(미디어 쿼리 · 변수 · 물려받는 글꼴 · `@font-face` · `@keyframes`)와 함께 통째로 뜯어 옵니다.
- 🎨 **시안 셋, 배치 셋.** 시안마다 주된 배치를 서로 다른 레퍼런스에서 가져옵니다. 한 배치에 색만 바꾼 시안 셋은 내지 않고, 모든 부분에 어디서 왔는지 표시가 붙습니다.
- 🧾 **형용사 대신 영수증.** `trace` 가 시안의 CSS 를 선언 하나하나 레퍼런스 코드와 대조해, 값만 베낀 시안 · 서로 닮은 시안 · 아무도 열어 보지 않은 레퍼런스를 잡아냅니다.
- 🌐 **실제 페이지로 퍼블리싱합니다.** 시맨틱하고 반응형이며 접근성을 갖춘 HTML · CSS 를 짓고, `audit` 이 점검합니다. 레퍼런스의 서버에서 불러오는 것이 남아 있으면 그것도 잡습니다.
- 🎤 **발표 자료와 대본까지.** 인터넷 없이 도는 HTML 파일 하나에 발표자 화면 · 한눈 보기 · 연습용 대본 쪽 · PDF 인쇄가 들어 있고, 장마다 대본이 붙고 전체 발표 시간이 계산됩니다.
- 🪶 **가볍습니다.** 파이썬 3.9 이상, 표준 라이브러리만 씁니다. Chrome 이 있으면 화면 촬영에 씁니다.

## 설치

### Claude Code

```
/plugin install design --marketplace aiopshwang/deepdive-design
```

예전 판에서는 `/plugin marketplace add aiopshwang/deepdive-design` 뒤에 `/plugin install design@deepdive-design`.

### Codex

```
codex plugin marketplace add aiopshwang/deepdive-design
codex plugin add design@deepdive-design
```

갤러리를 열려면 네트워크가 필요합니다. Codex 의 `workspace-write` 샌드박스에서는 세션에서 켜 주세요. 예: `codex -c sandbox_workspace_write.network_access=true`.

### 두 도구 모두, 설치 스크립트로

```
git clone https://github.com/aiopshwang/deepdive-design
python3 deepdive-design/install.py
```

`~/.claude/skills` 와 `~/.codex/skills` 에 스킬을 링크합니다. `--project <폴더>` 는 그 프로젝트에만, `--check` 는 어디에 무엇이 깔렸는지, `--uninstall` 은 깐 것만 정확히 걷어 냅니다.

**설치 확인:** `python3 deepdive-design/skills/design/scripts/design.py doctor` 가 어느 갤러리에 닿는지, 화면 촬영에 어느 브라우저를 쓸지, deepdive 가 함께 깔렸는지 알려 줍니다.

## 쓰는 법

평소처럼 시키면 됩니다. 디자인 · 발표 자료 요청이면 스킬이 알아서 켜집니다.

| 이렇게 말하면 | 이렇게 나옵니다 |
|---|---|
| 「우리 회의록 앱 랜딩 페이지 시안 몇 개 레퍼런스 찾아서 뽑아 줘」 | 배치가 서로 다른 시안 셋, 나란히 보는 비교판, 쓴 레퍼런스마다의 영수증 |
| 「지금 우리 사이트랑 마음에 드는 사이트 두 개야: … 시안 좀」 | 지금 사이트를 먼저 받아 바탕으로 두고, 두 레퍼런스로 지은 시안 |
| 「시안 B 로 퍼블리싱까지 해 줘」 | `site/` 에 반응형 · 접근성을 갖춘 페이지, `audit` 점검까지 |
| 「투자자 대상 10분 발표 자료랑 대본 만들어 줘」 | 장마다 대본이 붙은 `deck.html`, 장별 시간이 적힌 `script.md` |

결과물은 모두 프로젝트 안에 남습니다:

```
design/<이름>/
  drafts/a/index.html · b/ · c/      시안마다 notes.md: 어느 레퍼런스에서 무엇을 가져왔고 무엇을 새로 지었는지
  board.html                         시안을 데스크톱 · 휴대폰 폭으로 나란히
  site/                              퍼블리싱한 페이지
  deck/deck.html · script.md         발표 자료와 대본
.deepdive/<날짜>-<이름>/              장부: 열어 본 갤러리 쪽 · 화면 그림 · 스타일시트 전부
```

## 결과물

### 발표 대본이 붙은 투자 피칭 자료

<p align="center">
  <img src="assets/slides.jpg" alt="Murmur 시드 투자 피칭 자료 9장 가운데 6장" width="100%">
</p>
<p align="center"><sub>장마다 대본이 붙은 Murmur 의 9장짜리 시드 투자 피칭. 7분 발표에 말하는 시간 6분 51초. 배치는 PPTNest 에서 찾은 실제 발표 자료(Snap · Flexport · Figma · ARK Invest · tag.)를 도구로 재서 가져왔고, 브랜드와 글자는 Zero 의 코드에서 왔습니다. <a href="https://aiopshwang.github.io/deepdive-design/examples/murmur/deck/deck.html">발표 자료 열기</a> (→ 로 넘기고, S 는 발표자 화면)</sub></p>

<p align="center">
  <img src="assets/presenter.jpg" alt="지금 장, 다음 장, 대본, 시계가 보이는 발표자 화면" width="88%">
</p>
<p align="center"><sub><b>S</b> 를 누르면 발표자 화면: 지금 장, 다음 장, 대본, 계획 대비 시간.</sub></p>

### 영수증

보고의 끝에는 에이전트가 쓰지 않는 줄이 붙습니다. `design.py trace` 가 시안과 받아 둔 레퍼런스 코드에서 직접 셉니다:

```text
시안의 뿌리: 시안 3 · 큰 부분 24 — 참고처에서 18 · 내가 지음 6 · 표시 없음 0 | 선언 1047 가운데 참고처의 코드에 있는 것 924 (88%)
            — 배치 443/524 · 글자 194/212 · 색 144/155 · 모양 113/119 · 움직임 0/1 · 변수 29/35
            | 참고처의 한 요소에 함께 있는 규칙 32 / 168 | 뼈대 닮음 평균 0.69
            | 쓴 참고처 3 — 코드를 연 것 3 · 원래 크기 그림이 있는 것 3 · 원래 크기로 본 기록이 있는 것 3 | 서로 닮은 시안 0쌍
```

<sub>위의 시안 셋을 만든 판에서, 2026년 12월 11일 실제 갤러리를 상대로 나온 줄 그대로입니다. 갤러리마다 무엇을 봤는지는 <a href="examples/">examples/</a> 에 있습니다.</sub>

## 이렇게 돕니다

<p align="center">
  <img src="assets/how-it-works.ko.svg" alt="deepdive-design 이 도는 차례: 브리프, 훑기, 크게 보기, 코드 받기, 뜯기, 시안, 맞대기, 마무리" width="100%">
</p>

| 걸음 | 하는 일 | 도구 |
|---|---|---|
| **1. 브리프** | 요청의 뜻을 읽고(「따뜻하게」 → 미색 바탕 · 세리프 제목 · 손맛 있는 사진 · 둥근 모서리), 지금 사이트와 브랜드를 먼저 열고, 무엇을 보기 전에 고르는 기준부터 적습니다 | `start` |
| **2. 훑기** | 갤러리 세 곳 이상, 곳마다 두 쪽 이상에서 후보 열두 개 이상을 모아, 기준으로 네댓 개에서 여덟 개까지 추립니다 | `scout` |
| **3. 크게 보기** | 전체 화면 그림을 받아 한 화면씩 잘라 모두 열고, 그림마다 본 것을 기록합니다 | `detail` · `seen` · `measure` |
| **4. 코드 받기** | 고른 사이트의 HTML 과 모든 스타일시트를 받아 토큰(색 · 글자 · 간격 · 격자 · 움직임)과 요소마다의 배치 지도를 만듭니다 | `capture` · `shoot` |
| **5. 뜯기** | 구획을 그 구획을 꾸미는 규칙 전부와 함께 통째로, 따로 열어 보는 미리보기까지 | `outline` · `lift` |
| **6. 시안** | 시안 셋, 시안마다 다른 레퍼런스의 배치에 사용자의 내용과 한국어에 맞춘 글자 짜임. 모든 부분에 출처 표시 | — |
| **7. 맞대기** | 시안을 레퍼런스 코드와 대조하고, 1440 · 390 폭으로 찍어 보고 깨진 곳을 고칩니다 | `trace` · `shoot` · `board` |
| **8. 마무리** | `audit` 으로 점검한 웹 페이지, 또는 `deck check` 로 시간을 맞춘 HTML 발표 자료와 대본 | `audit` · `deck` |

그다음 작업 과정을 보지 않은 다른 에이전트가 결과의 핵심 주장을 다시 열어 확인하고, 보고는 본 것 · 못 본 것 · 지어낸 것으로 끝납니다.

## HTML 발표 자료

`design.py deck new` 가 엔진이 든 HTML 파일 하나를 만듭니다. 두 번 눌러 열면 인터넷 없이 돕니다.

| 키 · 주소 | 하는 일 |
|---|---|
| → · Space · PageDown / ← · PageUp | 다음 · 이전, 한 걸음씩 나타내기까지 |
| **S** | 발표자 창: 지금 장, 다음 장, 대본, 계획 대비 시간 |
| **O** | 모든 장 한눈에 보기 |
| **F** · **B** · **T** | 전체 화면 · 화면 가리기 · 시계 다시 |
| `deck.html#7` | 7번 장에서 열기 |
| `?script` | 연습용으로 대본을 한 쪽에 |
| `?print` | 장마다 한 쪽씩, PDF 로 |

`deck script` 는 장마다의 시간과 누적 시간이 붙은 `script.md` 를 만들고, `deck check` 는 대본이 없는 장 · 글이 너무 많은 장 · 목표에서 10% 넘게 벗어난 발표 시간, 그리고 (브라우저가 있으면) 넘치거나 너무 작은 글자를 잡습니다.

## 명령

도구는 모두 한 스크립트, `python3 skills/design/scripts/design.py <명령>` 입니다. 표준 라이브러리만 씁니다.

<details>
<summary>명령 16개 모두 보기</summary>

| 명령 | 하는 일 |
|---|---|
| `doctor` | 갤러리에 닿는지 · 브라우저 · 그림 도구 · deepdive 를 봅니다 |
| `start <이름> --kind web\|deck` | 장부 · 브리프 · 결과물 폴더를 만듭니다 |
| `scout <장부> <갤러리 주소…>` | 갤러리 목록을 두 쪽 이상 읽어 번호 붙은 후보로. 스크립트로 그리는 갤러리는 쪽에 실린 데이터에서 읽습니다 |
| `detail <장부> C03 C07…` | 후보의 상세 쪽: 원래 크기 그림 · 실제 사이트 · 디자인 사양 파일 |
| `capture <장부> <주소…>` | 사이트의 HTML 과 모든 스타일시트를 받아 `tokens.md` 와 배치 지도 `outline.txt` 를 씁니다 |
| `outline` · `lift <장부> R02 @45` | 배치 지도를 보고, 구획 하나를 그 CSS 와 함께 뜯습니다 |
| `shoot <주소\|파일\|R02>` | 1440 · 390 폭 전체 화면 촬영. `--dom` 은 스크립트가 그린 뒤의 HTML 을 저장합니다 |
| `tiles` · `measure` | 긴 그림을 한 화면씩 자르기 · 그림만 있는 레퍼런스의 바탕 · 여백 · 색 · 띠 재기 |
| `seen <장부> <그림…> --what "…"` | 그림을 원래 크기로 열어 봤다는 기록과 본 것 |
| `trace <장부> <시안…>` | 시안을 레퍼런스 코드와 대조해 장부에 뿌리를 적습니다 |
| `board <장부>` | 비교판: 시안마다 데스크톱 · 휴대폰 폭과 메모 |
| `deck new\|engine\|check\|script\|pdf` | HTML 발표 자료의 뼈대 · 점검 · 대본 · PDF |
| `audit <쪽…>` | 퍼블리싱 전 점검: 머리 · 제목 · 그림 · 이름 없는 단추 · 없는 파일 · 바깥 서버 · 대비 |
| `check <장부>` | 마지막 보고에 들어갈 수를 모두 셉니다 |

</details>

## 갤러리

| 갤러리 | 쓰임 | 스킬이 가져오는 것 |
|---|---|---|
| [Land-book](https://land-book.com/) | 랜딩 페이지 · 웹사이트 | 전체 화면 그림과 실제 사이트 |
| [Lapa Ninja](https://www.lapa.ninja/) | 갈래별 랜딩 페이지 | 예시와 실제 사이트 |
| [Siteinspire](https://www.siteinspire.com/) | 편집 · 타이포 · 포트폴리오 | 실제 사이트 |
| [Refero](https://refero.design/) | 실제 서비스 화면 | 화면 · 글꼴 · 색 |
| [Mobbin](https://mobbin.com/explore/web) | 웹 앱 화면과 흐름 | 원래 크기 화면 |
| [Design Bookmark](https://designbookmark.com/) | UI 키트 · 컴포넌트 라이브러리 | 그 도구의 사이트와 코드 |
| [Deck.Gallery](https://www.deck.gallery/) | 실제 스타트업 피칭 자료 | 슬라이드 그림 |
| [Pitch](https://pitch.com/presentations) | 발표 템플릿 | 장의 차례와 미리보기 |
| [PPTNest](https://www.pptnest.com/) | 장 종류별 슬라이드 | 디자인 설명이 붙은 슬라이드 |
| [SlideStart](https://www.slidestart.com/slides) | 컨설팅 슬라이드 | 원래 크기 슬라이드 |
| [Slides.Wiki](https://slides.wiki/) | 대기업 투자자 발표 자료 | 덱마다 Markdown 디자인 사양 |

갤러리마다 쓰는 법은 [references/galleries.md](skills/design/references/galleries.md) 에 있고, 직접 고른 목록을 줘도 됩니다.

## deepdive 와 함께 쓰면 더 좋습니다

deepdive-design 은 겉핥기를 막는 스킬 [deepdive](https://github.com/aiopshwang/deepdive-skill) 위에서 돕니다: 시작 전에 무엇을 열지 말하고, 실물을 열고, 결론마다 읽은 곳을 달고, 다른 눈이 확인하고, 영수증으로 끝냅니다. deepdive 의 장부 도구를 싣고 있어 혼자서도 돌고, deepdive 를 함께 깔면 요청마다 깊이 점검이 켜집니다.

## 자주 묻는 질문

**남의 웹사이트를 베끼는 건가요?**
디자이너가 레퍼런스를 공부하듯 코드를 열어 보고, 거기서 찾은 배치와 컴포넌트로 짓습니다. 내용은 언제나 사용자의 것입니다. 레퍼런스의 사진 · 로고 · 글 · 글꼴 파일은 싣지 않고, 레퍼런스의 서버에서 불러오는 것이 남아 있으면 `audit` 이 잡습니다.

**브라우저가 꼭 있어야 하나요?**
아닙니다. Chrome · Chromium · Edge · Brave 가운데 하나가 있으면 레퍼런스 사이트와 자기 시안을 실제로 찍어 보고, 없으면 갤러리의 원래 크기 그림으로 봅니다.

**제가 고른 레퍼런스를 줘도 되나요?**
네. 링크를 주면 그것부터 엽니다. 지금 사이트를 주면 그것도 받아, 그 내용과 브랜드를 지킬 것으로 둡니다.

**파일은 어디에 남나요? 밖으로 나가는 게 있나요?**
프로젝트 안에 남습니다. 시안은 `design/`, 받은 것은 모두 `.deepdive/`. 일에 필요한 갤러리와 사이트만 받고, 어디로도 보내지 않습니다.

**한 번 도는 데 얼마나 걸리나요?**
위의 판에서 첫 갤러리 쪽부터 비교판에 시안 셋이 오르기까지 14분쯤, 대본이 붙은 발표 자료는 17분쯤 더 걸렸습니다. 도구가 쓰는 시간은 짧습니다: 목록 6쪽 훑기, 후보 8개 열기, 사이트 세 곳의 코드 받기까지 3분이 안 됐습니다.

## 저장소에 든 것

| 자리 | 무엇 |
|---|---|
| [`skills/design/`](skills/design/) | 스킬: `SKILL.md`, 갤러리 · 퍼블리싱 · 발표 자료 · 확인 안내서, `scripts/` 의 도구, `assets/` 의 발표 엔진 |
| [`examples/`](examples/) | 위에 보인 시안과 발표 자료, 에이전트가 만든 그대로, 그리고 그 판의 기록 |
| [`bench/`](bench/) | 로컬 시험장: 지어낸 갤러리와 레퍼런스 사이트 다섯 곳 |
| [`tests/`](tests/) | `python3 -m unittest discover -s tests` |
| [`evals/`](evals/) | `claude plugin eval` 꼴의 시험 문제 |
| [`install.py`](install.py) | 설치 · `--check` · `--uninstall` |

## 기여

이슈와 풀 리퀘스트를 환영합니다. 가장 반가운 것: 구조가 바뀐 갤러리, `capture` · `lift` 가 잘못 읽는 사이트, 사용자로서 되돌려 보내고 싶은 시안. [CONTRIBUTING.md](CONTRIBUTING.md) 를 봐 주세요. 바뀐 것은 [CHANGELOG.md](CHANGELOG.md) 에 있습니다.

## 라이선스

[MIT](LICENSE)
