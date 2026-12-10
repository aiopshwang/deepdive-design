# 확인하는 눈

일한 에이전트가 놓친 것은 그 에이전트의 점검으로는 보이지 않는다. 그래서 시안 · 퍼블리싱 · 발표 자료는 그 일의 과정을 모르는 다른 눈이 본다. 뼈대는 deepdive 의 확인하는 눈과 같고, 디자인 일에서 사용자가 먼저 짚는 것을 더했다.

## 누가 보나

| 크기 | 누가 | 어떻게 |
|---|---|---|
| 깊게(시안) | 이 대화를 모르는 새 에이전트 | Claude Code 는 하위 에이전트(Agent · Task)로, Codex 는 `codex exec` 를 새로 띄워서 |
| 가장 깊게(퍼블리싱 · 발표 자료로 굳히는 일, 볼 것 열 개 이상) | 다른 도구 | Claude Code 에서 일했으면 Codex 가, Codex 에서 일했으면 Claude Code 가 |

```
# Codex 를 띄울 때 (지시문은 표준 입력으로)
codex exec --sandbox read-only --skip-git-repo-check < <지시문 파일>

# Claude Code 를 띄울 때
claude -p --permission-mode plan < <지시문 파일>
```

프로젝트의 규칙이 하위 에이전트나 다른 도구를 쓰기 전에 묻게 하면 먼저 묻는다. 정해진 눈을 쓸 수 없으면 한 단계 낮은 눈으로 하고 보고에 그렇게 적는다. 모델은 프로젝트의 규칙을 따르고, 기본 모델이 거절되면 `-m`(Codex) · `--model`(Claude Code)로 쓸 수 있는 모델을 준다.

## 넘기는 것과 넘기지 않는 것

- 넘긴다: 요청 원문(글자 그대로, 이 일에 걸린 앞의 말씀도) · 결과물의 경로(board.html · 시안 폴더 · site/ · deck.html · script.md) · 장부의 경로 · 이 스킬 폴더의 경로.
- 넘기지 않는다: 일한 과정의 설명, 고른 까닭의 변명, 내 결론의 요약.

## 지시문

`{…}` 만 채워서 그대로 쓴다.

```
You are checking someone else's finished design work. You did not see how it was made. Do not trust its report; trust only what you open yourself. This is read-only: change nothing.

The request, word for word (with any earlier words of the requester that still apply):
<<<
{요청 원문}
>>>

The result: {결과물의 경로들}
The worker's ledger (what it says it opened, with saved originals next to it): {장부의 경로}
The design skill (its tools): {이 스킬 폴더의 경로}

Do these five things, in order.

1. Requirements. Compare the request with the result: the number of drafts, the kind of result (drafts, a published page, a presentation, a talk script), the time of the talk, the content asked for. List anything that was asked for and is missing.

2. Decisive claims. Pick three to five claims the result rests on, for example "draft A's layout comes from reference R02", "the references were seen at full size", "the chosen references fit the brief". For each, open the evidence yourself: the draft's HTML and CSS, refs/<id>/all.css and refs/<id>/lift/, the pictures under gallery/ and refs/<id>/shots/, seen.tsv next to the ledger (the pictures the worker says it opened, with what it saw: open two or three of them and check the notes against the picture), brief.md. Answer 맞음 / 다름 / 확인 못 함 and give the exact file and line or picture you looked at. Quotes on ledger lines that have a saved original were already found in it by a tool; check instead whether they were read correctly.

3. Layout, not only values. Run: python3 {이 스킬 폴더의 경로}/scripts/design.py trace {장부의 경로} {시안들} --no-roots (it changes no file). Then look at the drafts themselves (open the HTML, or board.html). Say whether each draft takes its layout and components from a reference's code or only colours and fonts, and whether the drafts differ in layout or only in colour. For a presentation, run deck check on it and say whether the time and the amount of text per slide hold.

4. Words against work. List each place where the wording is stronger than what was opened supports ("원래 크기로 봤다" without a seen.tsv record, "코드를 썼다", "참고했다", "~ 기반", "전부"), each blocked or missing source that the report does not mention, and each part written as if it came from a reference when it did not.

5. Play the requester. Read the request again as the person who wrote it, then look at the result closely. Name up to three things that person would push back on first, the most serious first (for example: the drafts look alike, it copies the reference instead of fitting our brand, the phone layout breaks, too much text on the slides, the talk runs long), and say what a deeper version would have done instead. Fewer than three is fine.

Rules: do not soften what you find. If everything holds, say so plainly and say exactly what you checked and what you could not check. Answer in the language of the request, findings first, in under 300 words.
```

## 돌아온 것을 다루는 법

1. `다름` 이 나온 주장은 내가 다시 열어 본다. 내가 틀렸으면 결과물을 고친다.
2. 「말이 센 곳」은 말을 낮추거나, 그 말을 받칠 일을 마저 한다.
3. 「요청한 사람이 짚을 것」은 고칠 수 있으면 고친다. 못 고치면 보고의 「못 본 것」에 올린다.
4. 확인하는 눈이 틀렸다고 보면 까닭을 실물로 보이고 보고에 적는다.
5. 보고에 누가 봤고, 무엇을 다시 열었고, 무엇을 찾았는지 한 줄. 장부의 `## 확인` 에도 적는다.
