/* 편성안 고르기: 파티 후보에서 캐릭터가 겹치지 않는 편성을 찾고, 서로 다른 안을 여러 개 뽑음 (화면과 무관한 계산만) */

// 방랑자는 속성이 달라도 피로도를 공유 → 같은 캐릭터로 취급
export function gk(id) { return id && id.startsWith('rover_') ? 'rover' : id; }

export function pickDisjoint(lists, symmetric, limit = 140, reject = null) {
  // lists: 슬롯별 후보(각 후보는 _s 점수 보유, 내림차순). 캐릭터가 겹치지 않으면서 _s 합이 최대인 조합
  // reject(조합)이 참이면 그 조합은 건너뜀(앞의 안과 비슷한 편성 빼기)
  const k = lists.length;
  const L = lists.map(l => l.slice().sort((a, b) => b._s - a._s).slice(0, limit));
  const maxRest = new Array(k + 1).fill(0);
  for (let i = k - 1; i >= 0; i--) maxRest[i] = maxRest[i + 1] + (L[i][0] ? L[i][0]._s : 0);
  let best = -Infinity, bestSel = null, iter = 0;
  function dfs(i, used, acc, sel, minIdx) {
    if (++iter > 400000) return;
    if (i === k) { if (acc > best && !(reject && reject(sel))) { best = acc; bestSel = sel.slice(); } return; }
    if (acc + maxRest[i] <= best) return;
    const list = L[i];
    for (let x = symmetric ? minIdx : 0; x < list.length; x++) {
      const t = list[x];
      if (acc + t._s + maxRest[i + 1] <= best) break;
      if (t.ids.some(id => id && used.has(gk(id)))) continue;
      t.ids.forEach(id => id && used.add(gk(id)));
      sel.push(t);
      dfs(i + 1, used, acc + t._s, sel, x + 1);
      sel.pop();
      t.ids.forEach(id => id && used.delete(gk(id)));
      if (iter > 400000) return;
    }
    // 이 슬롯을 비우는 선택(캐릭터 부족 시)
    sel.push(null); dfs(i + 1, used, acc - 50, sel, minIdx); sel.pop();
  }
  dfs(0, new Set(), 0, [], 0);
  return bestSel || [];
}

/* 편성 기준에 맞춰 후보에 점수(_s)를 매김. slots: [{ type: 'team' | 'solo', locked, items: [{ ids, raw, bias }] }]
   raw: 피해, bias: 추천 조합 · 커뮤니티 가중치(균형 우선에만 씀 — 합산 우선은 화면에 보이는 피해만 봄)
   balance(균형 우선): 칸마다 최고 후보 대비 비율의 로그 합 → 한쪽으로 쏠리지 않음. 단일 캐릭터 칸은 0.35배
   sum(합산 피해 우선): 모든 칸을 같은 잣대(전체 최고 피해)로 나눠 그대로 더함 */
export function scoreSlots(slots, goal) {
  const val = x => goal === 'sum' ? Math.max(x.raw, 0) : x.raw * (x.bias ?? 1);
  const top = items => items.reduce((a, x) => Math.max(a, val(x)), 1);
  const all = Math.max(...slots.map(s => s.locked ? 1 : top(s.items)));
  return slots.map(s => {
    if (s.locked) return s.items.map(x => ({ ...x, _s: 0 }));
    if (goal === 'sum') return s.items.map(x => ({ ...x, _s: val(x) / all }));
    const best = top(s.items), w = s.type === 'solo' ? 0.35 : 1;
    return s.items.map(x => ({ ...x, _s: w * Math.log(Math.max(val(x) / best, 1e-4)) }));
  });
}

const isTeam = t => t.ids.filter(Boolean).length > 1;
const teamsOf = sel => sel.filter(t => t && !t.locked).map(t => t.ids.filter(Boolean).map(gk).sort().join('|')).sort().join(' / ');
const mainsOf = sel => sel.filter(t => t && !t.locked && isTeam(t)).map(t => gk(t.ids[0])).sort().join('|');
const empties = sel => sel.filter(t => !t).length;

/* 서로 다른 편성안을 점수 순으로 최대 n개. 첫 안은 가장 좋은 편성이고, 다음 안부터는
   앞의 모든 안과 메인 딜러 구성이 달라야 함(그런 편성이 없으면 세 명 조합이 하나라도 다른 편성) */
export function pickPlans(lists, n = 3) {
  const first = pickDisjoint(lists, false);
  if (!first.length) return [];
  const out = [first], gap = empties(first), teams = new Set([teamsOf(first)]), mains = new Set([mainsOf(first)]);
  while (out.length < n) {
    const same = sel => empties(sel) > gap || teams.has(teamsOf(sel));
    let sel = pickDisjoint(lists, false, 140, s => mains.has(mainsOf(s)) || same(s));
    if (!sel.length) sel = pickDisjoint(lists, false, 140, same);
    if (!sel.length) break;
    out.push(sel); teams.add(teamsOf(sel)); mains.add(mainsOf(sel));
  }
  return out;
}

/* 이미 순위를 매긴 안들에서 서로 다른 n개. 메인 딜러 구성이 다른 안을 먼저 뽑고, 모자라면 조합이 다른 안으로 채움(순위 순서 유지) */
export function distinctPlans(ranked, n = 3) {
  const teams = new Set(), mains = new Set(), keep = new Set();
  [true, false].forEach(strict => ranked.forEach(p => {
    if (keep.size >= n || teams.has(teamsOf(p)) || strict && mains.has(mainsOf(p))) return;
    keep.add(p); teams.add(teamsOf(p)); mains.add(mainsOf(p));
  }));
  return ranked.filter(p => keep.has(p));
}
