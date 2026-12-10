# 갤러리 안내

이 스킬이 기본으로 뒤지는 갤러리 11곳과 각 곳을 쓰는 법이다. 기계가 읽는 목록은 `assets/galleries.json` 이고, `design.py doctor` 가 그 목록으로 닿는지 본다. 사용자가 다른 목록(read.md 같은 파일)을 주면 `doctor --galleries <파일>` 로 그 목록을 쓴다.

> 출처: 아래의 갈래 · 주소 · 거르개는 2026-12-10 의 검색 결과 요약에서 온 것이다. 이 글을 쓴 세션은 네트워크가 막혀 사이트를 직접 열지 못했다. 그러니 주소가 바뀌었을 수 있고, 처음 쓸 때는 `scout` 의 결과로 실제 구조를 확인한다. 바뀐 것을 찾으면 이 글과 `galleries.json` 을 고친다.

## 고르는 법

| 일 | 먼저 볼 곳 | 함께 볼 곳 |
|---|---|---|
| 랜딩 페이지 · 홈페이지 | Land-book · Lapa Ninja · Siteinspire | Refero(구획의 짜임) · Design Bookmark(부품 코드) |
| 서비스 화면(대시보드 · 로그인 · 설정) | Refero · Mobbin | Land-book 의 SaaS 갈래 |
| 포트폴리오 · 브랜드 · 편집 디자인 | Siteinspire · Land-book | Lapa Ninja 의 Portfolio |
| 쇼핑몰 | Lapa Ninja · Land-book 의 Ecommerce | Refero 의 상품 쪽 |
| 투자 · 영업 발표 | Deck.Gallery · Pitch | PPTNest(장 종류별) |
| 보고 · 컨설팅형 발표 | SlideStart · Slides.Wiki | PPTNest 의 Business Review |
| 강의 · 워크숍 발표 | PPTNest · Pitch | 웹 갤러리의 글자 · 색 |

발표 자료도 웹 갤러리를 본다. 슬라이드의 글자 짜임과 색은 잘 만든 웹 쪽에서 더 잘 보이고, 웹 참고처는 코드를 열 수 있다.

## 웹 갤러리

### Land-book — https://land-book.com/

- 무엇: 날마다 고르는 웹사이트 모음. 랜딩 페이지 갈래만 수천 개.
- 들어갈 곳: `https://land-book.com/design/landing-page` · 갈래별 `https://land-book.com/design/website/saas` 같은 꼴 · 한 쪽짜리만 `?type=single-page` · 색으로 거르기 `?color=ffd500&colorSensitiveness=3` · 다음 쪽 `?page=2`.
- 거르개: 업종 · 스타일 · 종류 · 글자 · 색 · 만든 도구(Framer 등).
- 안쪽: 카드 → 상세 쪽(전체 화면 그림과 실제 사이트 링크). 그림 내려받기는 유료(Pro)라고 적혀 있다. 원래 크기를 보는 데는 상세 쪽의 그림이나 실제 사이트(`shoot`)로 된다.

### Siteinspire — https://www.siteinspire.com/

- 무엇: 손으로 고른 8천 곳이 넘는 사이트. 광고로 끼운 곳이 없다고 밝힌다.
- 들어갈 곳: `https://www.siteinspire.com/websites/category/minimal` · `/typographic` · `/portfolio` · 여러 갈래를 겹치면 `https://www.siteinspire.com/websites?categories=14+135`.
- 거르개: 스타일(미니멀 · 글자 중심 · 격자 · 특이한 배치 · 흑백 · 일본풍 …) · 종류(포트폴리오 · 에이전시 · 쇼핑몰 …) · 주제(업종).
- 안쪽: 상세 쪽에서 실제 사이트로 간다. 디자인 스튜디오 · 에이전시가 많아 편집 디자인 · 글자 짜임을 볼 때 좋다.

### Lapa Ninja — https://www.lapa.ninja/

- 무엇: 랜딩 페이지 7천여 개. 날마다 더한다.
- 들어갈 곳: `https://www.lapa.ninja/post/`(전체, `/post/page/2/` 처럼 쪽을 넘긴다) · 갈래 `https://www.lapa.ninja/category/app/` · `/ecommerce/` · `/portfolio/` · `/creative/` · `/illustration/`.
- 안쪽: 예마다 전체 쪽 그림과 실제 사이트 링크. 갈래 쪽 아래에 그 갈래의 쪽이 보통 갖추는 것(첫 화면 · 증거 · 행동 단추)을 적은 글이 있다.

### Refero — https://refero.design/

- 무엇: 실제로 나온 제품의 화면(웹 7만여 · iOS 6만여)을 쪽 종류 · UX 패턴 · UI 부품 · 글꼴 · 색(hex)으로 찾는 곳.
- 들어갈 곳: `https://refero.design/` 의 찾기 · 화면 하나는 `https://refero.design/screens/<번호>` 꼴.
- 안쪽: 화면 그림과 메타데이터(글꼴 · 색). 에이전트를 위한 MCP 서버가 있다(`https://refero.design/mcp`, 문서 `https://doc.refero.design/`). 세션에 Refero MCP 가 이어져 있으면 그것으로 찾는 것이 가장 정확하다. 스크립트가 그리는 쪽이라 `scout` 이 카드를 못 찾으면 쪽에 실린 데이터나 그려진 DOM 으로 읽는다.

### Mobbin — https://mobbin.com/explore/web

- 무엇: 웹 앱의 화면 · 흐름(가입 · 결제 · 설정 …) · UI 부품 모음.
- 들어갈 곳: `https://mobbin.com/explore/web/screens/web-app-design` · 흐름 `https://mobbin.com/explore/web/flows` · 부품 `https://mobbin.com/explore/web/ui-elements`.
- 안쪽: 대부분 로그인해야 보인다. 로그인 없이 보이는 것까지만 보고, 나머지는 「못 본 것」에 적는다. 사용자의 계정을 묻거나 쓰지 않는다. 화면은 그림이라 코드는 그 앱의 실제 사이트(공개된 마케팅 쪽)에서 연다.

### Design Bookmark — https://designbookmark.com/

- 무엇: 디자인 도구 · 자료 3천여 개의 목록. 사이트 갤러리가 아니라 갤러리 · UI 묶음 · 애니메이션 부품 · 에이전트 스킬을 모아 둔 곳이다.
- 들어갈 곳: `https://designbookmark.com/design/ui-resources` · 움직이는 부품 `https://designbookmark.com/motion` · 도구 하나는 `https://designbookmark.com/tools/<이름>` 꼴.
- 쓰는 때: 부품의 코드(React 블록 · 마이크로 인터랙션)를 찾을 때, 다른 갤러리를 찾을 때. 목록 쪽의 카드는 도구 소개라서, 도구의 상세 쪽에서 실제 주소로 나가 그곳을 연다.

## 발표 자료 갤러리

### Deck.Gallery — https://www.deck.gallery/

- 무엇: 실제 회사의 투자 · 영업 덱 모음(200여 개).
- 들어갈 곳: `https://www.deck.gallery/category/pitch/` · 덱 하나는 `https://www.deck.gallery/deck/<이름>` 이나 `https://www.deck.gallery/<이름>/` 꼴.
- 안쪽: 덱 쪽에 갈래 · 업종 · 장 수와 슬라이드 그림. 전체 보관함은 가입해야 보인다고 적혀 있다. 그림만 있으니 `detail` 로 원래 크기 그림을 받고 `measure` 로 잰다.

### Pitch — https://pitch.com/presentations

- 무엇: Pitch 의 발표 서식 150여 개(투자 · 영업 · 마케팅 · 제품).
- 들어갈 곳: `https://pitch.com/templates` · `https://pitch.com/templates/collections/Pitch-deck` · `/Startups` · `/Sales` · 서식 하나는 `https://pitch.com/templates/<이름>-<번호>` 꼴.
- 안쪽: 서식 쪽의 슬라이드 미리보기. 편집하려면 계정이 있어야 한다. 장의 차례(문제 → 해결 → 시장 → 사업 모델 …)를 줄거리의 참고로 쓰기 좋다.

### PPTNest — https://www.pptnest.com/

- 무엇: 실제 덱 · 보고서 · 키노트의 슬라이드를 디자인 설명과 함께 모은 곳.
- 들어갈 곳: 장 종류 `https://www.pptnest.com/slide-type/cover-slide-examples` · `/team-slide-examples` · `/timeline-roadmap-slide-examples` · `/case-study-slide-examples` · 스타일 `https://www.pptnest.com/style/creative-presentation-design` · 덱 종류 `https://www.pptnest.com/deck-type/business-review-report-examples` · 슬라이드 하나는 `https://www.pptnest.com/slides/<이름>`.
- 쓰는 법: 장의 목적(표지 · 목차 · 숫자 · 비교 · 팀 …)으로 먼저 찾고 스타일 · 업종으로 좁힌다. 이 곳의 안내 글도 같은 차례를 권한다.

### SlideStart — https://www.slidestart.com/slides

- 무엇: 컨설팅 회사 슬라이드 1만여 장(Analyst Academy).
- 들어갈 곳: `https://www.slidestart.com/slides?type=Title` · 회사별 `?company=EY` · 장 종류 `https://www.slidestart.com/slide-type/graphic` · 슬라이드 하나는 `https://www.slidestart.com/slides/slide-400` 꼴.
- 안쪽: 무료로는 일부(1천 장)만 보인다고 적혀 있다. 숫자 · 표 · 도해가 많은 보고형 발표의 짜임을 볼 때 쓴다.

### Slides.Wiki — https://slides.wiki/

- 무엇: 대기업의 투자자 덱을 디자인 체계로 풀어 둔 곳(BCG · Capital One · McKesson …).
- 들어갈 곳: `https://slides.wiki/` · 덱 하나는 `https://slides.wiki/presentations/<회사>` 꼴.
- 안쪽: 덱마다 **내려받을 수 있는 Markdown 디자인 사양**이 있다. 이것이 그림만 있는 발표 참고처의 「코드」다. `detail` 이 사양 파일을 받아 장부의 원문에 붙이고, 시안의 값을 그 사양과 맞댄다. 같은 이름의 사이트에 구글 슬라이드 · 파워포인트 사용법 글도 섞여 있으니 그런 쪽은 거른다.

## 스크립트가 그리는 갤러리

요즘 갤러리는 목록을 스크립트로 그리는 곳이 많다. `scout` 은 먼저 쪽에 실린 데이터(`__NEXT_DATA__` 같은 JSON)를 읽는다. 그래도 카드가 없으면:

1. 브라우저가 있으면 `design.py shoot <목록 주소> --dom` 으로 그려진 DOM 을 떠서 `scout <장부> <목록 주소> --html-file <뜬 파일>`.
2. 세션에 브라우저 도구(Claude in Chrome · 내장 브라우저)가 있으면 그것으로 열어 DOM 을 파일로 남겨 같은 길로.
3. 둘 다 안 되면 그 갤러리는 「못 본 것」이다.
