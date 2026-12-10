# 웹 퍼블리싱

고른 시안을 실제로 올릴 수 있는 쪽으로 짓는 기준이다. 시안이 「보이는 것」이었다면 퍼블리싱은 「누가 어떤 화면 · 어떤 손으로 열어도 그대로 쓰이는 것」이다.

## 먼저 정할 것

- **어디에 짓나.** 사용자의 프로젝트에 이미 틀(React · Next.js · Vue · Astro · 워드프레스 …)이 있으면 그 틀과 그 프로젝트의 규칙을 따른다. 시안의 배치와 부품을 그 틀의 컴포넌트로 옮기고, 값은 그 프로젝트의 방식(CSS 변수 · 테마 설정 · Tailwind 설정)으로 둔다. 틀이 없으면 아래의 맨 HTML · CSS 로 짓는다.
- **무엇을 내나.** 한 쪽(랜딩)인지 여러 쪽인지, 문의 양식이 실제로 어디로 가야 하는지. 모르는 것은 자리만 만들고 「바꿀 것」 목록에 적는다.

## 폴더

```
design/<이름>/site/
  index.html
  css/tokens.css      :root 의 값(색 · 글꼴 · 간격 · 모서리 · 그림자 · 움직임)
  css/layout.css      쪽의 짜임(격자 · 구획 · 중단점)
  css/components.css  부품(단추 · 카드 · 표 · 양식 …)
  js/                 꼭 필요할 때만(메뉴 열기 같은 것)
  assets/img/ · assets/fonts/ · favicon.svg
  README.md           여는 법 · 바꿀 것(사진 자리 · 양식 주소 · 글)
```

작은 한 쪽이면 css 를 하나로 둬도 된다. 시안에서 뜯어 온 규칙 앞의 `/* @ref R02 */` 는 그대로 둔다(맞대기와 나중의 고침에 쓴다). 사용자가 깨끗한 파일을 원하면 맨 마지막에 `audit --strip-marks` 로 걷는다.

## 시안에서 퍼블리싱으로

1. 시안의 값을 `tokens.css` 의 변수로 모은다. 같은 색 · 같은 간격이 여러 이름으로 흩어져 있으면 하나로.
2. 배치 코드는 뜯어 온 짜임을 지킨다. 다시 짓지 않는다. 고친 곳은 notes 에 적는다.
3. 쓰지 않는 규칙을 걷는다. 참고처에서 딸려 온 규칙 가운데 이 쪽의 요소에 걸리지 않는 것.
4. 내용을 사용자의 것으로 마저 바꾼다. 남은 자리 글은 `audit` 이 「초안의 흔적」으로 건다.

## HTML

- `<html lang="ko">` · `<meta charset="utf-8">` · `<meta name="viewport" content="width=device-width, initial-scale=1">`.
- `<title>` 과 `<meta name="description">`, 공유 미리보기(`og:title` · `og:description` · `og:image` · `og:type`), `<link rel="icon" href="favicon.svg">`.
- 구획은 `header` · `nav` · `main` · `section`(제목이 있는 덩어리) · `footer`. 제목은 한 쪽에 `h1` 하나, 단계를 건너뛰지 않는다.
- 누르면 다른 곳으로 가면 `a`, 이 쪽에서 무엇을 하면 `button`. 아이콘만 있는 단추에는 `aria-label`.
- 입력 칸마다 `label`. 양식의 `action` 을 모르면 비워 두지 말고 바꿀 것에 적는다.
- 맨 위에 본문으로 건너뛰는 링크(`<a class="skip" href="#main">본문으로</a>`).

## 반응형

- 참고처에서 가져온 중단점을 쓰고, 390 · 768 · 1024 · 1440 폭에서 본다. 390 폭에서 가로로 넘치지 않는다.
- 글자 크기는 `clamp()` 로 흐르게 하되, 본문은 휴대폰에서 16px 아래로 내리지 않는다.
- 누르는 것은 44×44px 이상.
- 그림: `width` · `height`(또는 `aspect-ratio`)를 적어 뜨는 동안 화면이 밀리지 않게. 첫 화면 밖의 그림은 `loading="lazy"`, 첫 화면의 큰 그림은 `fetchpriority="high"`. 큰 그림은 `srcset` · `sizes` 와 webp · avif.

## 접근성

- 글자와 바탕의 대비 4.5:1 이상(큰 제목은 3:1). `audit` 이 같은 규칙에 함께 적힌 색 쌍을 잰다. 바탕이 다른 규칙에 있으면 직접 본다.
- 키보드로 모든 것에 닿고, 닿은 곳이 보인다(`:focus-visible` 의 테두리를 지우지 않는다).
- 그림의 `alt`: 뜻이 있으면 무엇을 보여 주는지, 꾸밈이면 `alt=""`.
- 움직임은 `@media (prefers-reduced-motion: reduce)` 에서 끈다.

## 빠르기

- 바깥 서버에 기대지 않는다. 글꼴은 직접 싣거나 시스템 글꼴 목록으로(한국어: `Pretendard, "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", sans-serif`). 직접 싣는 글꼴은 `font-display: swap` 과, 첫 화면에 쓰는 하나만 `preload`.
- 참고처의 서버에서 아무것도 불러오지 않는다(그림 · 글꼴 · 스크립트). `audit --ledger` 가 건다.
- 분석 · 추적 스크립트는 사용자가 청할 때만.

## 한국어

- 제목 · 짧은 글에 `word-break: keep-all`, 긴 낱말이 넘칠 수 있는 곳에 `overflow-wrap: anywhere`.
- 본문 줄 높이 1.6~1.8, 제목은 1.2~1.35. 영문 글꼴의 좁은 자간(-0.03em 같은 것)을 한글에 그대로 쓰면 글자가 붙는다. 한글 제목은 -0.01~-0.02em 안에서 본다.
- 숫자 · 영문이 섞인 제목은 줄이 어디서 꺾이는지 390 폭에서 본다. `keep-all` 도 숫자 · 기호 뒤에서는 끊기를 막지 못해 「15%」 다음의 「를」이 홀로 다음 줄로 떨어질 수 있다. 숫자와 조사를 `<span class="nowrap">15%를</span>`(`white-space: nowrap`)으로 묶는다.

## 점검과 넘기기

```
design.py audit design/<이름>/site --ledger <장부>
design.py shoot design/<이름>/site/index.html          # 브라우저가 있으면 1440 · 390 폭
```

`audit` 의 오류는 모두 고친다. 경고는 고치거나, 그대로 두는 까닭을 README 에 적는다. 찍은 화면을 열어 깨진 곳을 본다. 브라우저 도구가 있으면 Tab 으로 처음부터 끝까지 지나가 본다. README 에 여는 법과 「바꿀 것」(사진 자리 · 양식 주소 · 확인하지 못한 글)을 적고 보고한다.
