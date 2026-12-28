# 편성안 비교 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 자동 편성이 편성안을 최대 3개 만들고, 사용자가 비교해 고르게 한다.

**Architecture:** 편성안 고르기(점수 · 겹치지 않는 조합 · 안끼리 다르게)는 화면과 무관한 순수 함수로 `src/plans.js`에 둔다. `src/app.js`는 후보를 만들어 넘기고, 받은 안을 `state.plans`(메모리 전용)에 두고 그린다.

**Tech Stack:** Vite 5, 바닐라 JS, 테스트는 Node 내장 `node --test`(새 의존성 없음)

**Spec:** `docs/superpowers/specs/2026-12-28-party-plan-compare-design.md`

## Global Constraints
- 피해 계산식 불변. 균형 우선 1안 = 1.0.37 결과.
- 안은 최대 3개. 저장(localStorage) · 공유 · 계정 동기화에는 고른 안과 `settings.goal`만.
- `settings.goal`: `'balance'`(기본) | `'sum'`. 그 밖의 값은 `'balance'`로 취급.
- 화면 문구는 한국어, 기존 `.seg` · `.chip` 스타일과 `aria-pressed` 방식을 따른다.

## Review Focus
- 보유 캐릭터가 9명 안팎으로 적을 때: 안이 1~2개로 줄고 빈 칸이 늘지 않아야 함 → Task 1
- 모든 파티를 고정하고 자동 편성: 안 1개, 비교 칸 숨김 → Task 1
- 다른 안을 보다가 돌아왔을 때 직접 바꾼 캐릭터 · 고정이 남아야 함 → Task 2
- 보유 무기 모드: 안마다 무기를 따로 나눠 계산하고, 합산 우선이면 화면 합산이 높은 순서여야 함 → Task 2
- 비교 중에 파티 수를 바꾸거나 새로 고침: 예전 안이 남지 않고 오류가 없어야 함 → Task 2

### Task 1: 편성안 고르기 (`src/plans.js`)
**Files:** Create `src/plans.js`, `test/plans.test.js` · Modify `package.json`(`"test": "node --test test/*.test.js"`), `src/app.js`(`gk`, `pickDisjoint`를 옮기고 import)

**Interfaces — Produces:**
- `gk(id) -> string` — 방랑자 묶기(기존 그대로)
- `pickDisjoint(lists, symmetric, limit = 140, reject = null) -> sel[]` — `reject(sel)`이 참인 조합은 건너뜀. 없으면 `[]`
- `scoreSlots(slots, goal) -> lists` — `slots: [{ type: 'team' | 'solo', locked?, items: [{ ids, raw }] }]`, 항목에 `_s`를 붙임. balance: `ln(raw/칸 최고)`(단일 ×0.35), sum: `raw/전체 최고`, 고정 칸은 0
- `pickPlans(lists, n = 3) -> sel[][]` — 첫 안은 `pickDisjoint(lists, false)`와 같음

- [ ] 테스트 작성 → 실패 확인 → 구현 → `npm test` 통과 → 커밋

### Task 2: 계산 · 상태 · 화면 (`src/app.js`, `index.html`, `src/styles/app.css`)
**Interfaces — Consumes:** Task 1의 `scoreSlots`, `pickPlans`
**Produces:** `planPartiesGen(pool, parties) -> parties[][]`, `evalParty(p, parties = state.parties)`, `wAlloc(parties = state.parties)`, `planStats(parties) -> { rs, total, weak, noHeal, rank }`, `state.plans = { list, sel } | null`, `choosePlan(i)`

- [ ] `#seg-goal`(편성 기준) · `#plans`(비교 카드) 추가, 합산 우선이면 실제 계산값 순으로 정렬
- [ ] 브라우저 점검: 1.0.37과 균형 1안 비교, 합산 1안 ≥ 균형 1안 합산, 고정 · 직접 수정 유지, 파티 수 변경, 새로 고침, 단일 캐릭터 4~7파티, 보유 무기, 휴대폰 폭
- [ ] 커밋

### Task 3: 설명 · 버전
**Files:** `index.html`(사용 설명), `src/data/patch-notes.json`(1.0.38), `package.json`, `README.md`
- [ ] 문구 반영 → `npm test && npm run build` → 커밋
