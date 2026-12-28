import test from 'node:test';
import assert from 'node:assert/strict';
import { gk, pickDisjoint, scoreSlots, pickPlans, distinctPlans } from '../src/plans.js';

const T = (s, raw) => ({ ids: s.split(''), raw }); // 'ABC' → 메인 A · 서브 B · 서포터 C
const names = sel => sel.map(t => t ? t.ids.filter(Boolean).join('') : '-').join(' ');
const team = items => ({ type: 'team', items });
const plans = (slots, goal, n) => pickPlans(scoreSlots(slots, goal), n);

test('방랑자는 속성이 달라도 같은 캐릭터로 친다', () => {
  assert.equal(gk('rover_aero'), gk('rover_havoc'));
  assert.equal(gk('anna'), 'anna');
});

test('균형 우선과 합산 피해 우선은 서로 다른 편성을 고른다', () => {
  // ABC+DEF: 100+30=130(곱 3000) / ABF+DEC: 60+60=120(곱 3600)
  const slots = [team([T('ABC', 100), T('ABF', 60)]), team([T('DEF', 30), T('DEC', 60)])];
  assert.equal(names(plans(slots, 'balance')[0]), 'ABF DEC');
  assert.equal(names(plans(slots, 'sum')[0]), 'ABC DEF');
});

test('합산 피해 우선은 구역이 달라도 피해를 같은 잣대로 더한다', () => {
  // 구역마다 최고치로 나누면 둘째 구역의 작은 차이가 부풀려져 AXY를 놓침
  const slots = [team([T('AXY', 1000), T('ABC', 900)]), team([T('DXY', 20), T('DEF', 10)])];
  assert.equal(names(plans(slots, 'sum')[0]), 'AXY DEF');
});

test('알 수 없는 기준은 균형 우선으로 본다', () => {
  const slots = [team([T('ABC', 100), T('ABF', 60)]), team([T('DEF', 30), T('DEC', 60)])];
  assert.deepEqual(plans(slots, undefined), plans(slots, 'balance'));
});

test('첫 안은 기존 탐색 결과와 같다', () => {
  const lists = scoreSlots([team([T('ABC', 9), T('DEF', 8), T('GHI', 7)]), team([T('ABC', 5), T('DEF', 9), T('GHI', 4)])], 'balance');
  assert.deepEqual(pickPlans(lists)[0], pickDisjoint(lists, false));
});

test('다음 안은 메인 딜러 구성이 달라야 한다', () => {
  // 서포터만 다른 ABX가 2위지만, 메인이 다른 MNO를 2안으로 내놓음
  const slots = [team([T('ABC', 100), T('ABX', 99), T('MNO', 70), T('PQR', 60)]), team([T('DEF', 100)])];
  assert.deepEqual(plans(slots, 'balance').map(names), ['ABC DEF', 'MNO DEF', 'PQR DEF']);
});

test('구역만 맞바꾼 편성은 다른 안이 아니다', () => {
  const both = [T('ABC', 100), T('DEF', 90)];
  assert.equal(plans([team(both), team(both)], 'balance').length, 1);
});

test('같은 세 명에서 메인만 바꾼 편성은 다른 안이 아니다', () => {
  assert.equal(plans([team([T('ABC', 100), T('BAC', 90)])], 'balance').length, 1);
});

test('메인을 바꿀 수 없으면 세 명 조합이 다른 편성이라도 내놓는다', () => {
  const slots = [team([T('ABC', 100), T('ABX', 90)]), team([T('DEF', 100)])];
  assert.deepEqual(plans(slots, 'balance').map(names), ['ABC DEF', 'ABX DEF']);
});

test('캐릭터가 모자라면 빈 칸을 늘려 가며 안을 채우지 않는다', () => {
  const both = [T('ABC', 100), T('DEF', 90), T('AEF', 50)];
  const got = plans([team(both), team(both)], 'sum');
  assert.equal(got.length, 1);
  assert.ok(got[0].every(Boolean));
});

test('고정한 파티는 모든 안에 그대로 있고, 모두 고정하면 안은 하나다', () => {
  const lock = s => ({ type: 'team', locked: true, items: [{ ids: s.split(''), locked: true }] });
  const free = team([T('DEF', 100), T('GHI', 80), T('JKL', 60)]);
  const got = plans([lock('ABC'), free], 'sum');
  assert.deepEqual(got.map(names), ['ABC DEF', 'ABC GHI', 'ABC JKL']);
  assert.equal(plans([lock('ABC'), lock('DEF')], 'sum').length, 1);
});

test('단일 캐릭터 칸이 섞여도 파티 메인으로 안을 가른다', () => {
  const solo = { type: 'solo', items: [{ ids: ['S', null, null], raw: 30 }, { ids: ['U', null, null], raw: 29 }] };
  const got = plans([team([T('ABC', 100), T('MNO', 70)]), solo], 'balance', 2);
  assert.deepEqual(got.map(names), ['ABC S', 'MNO S']);
});

test('한 캐릭터가 두 파티에 들어가지 않고 안은 최대 3개다', () => {
  const pool = []; const L = 'ABCDEFGHIJKLMNO';
  for (let i = 0; i < 13; i++) for (let j = 0; j < 15; j++) if (j !== i && j !== i + 1) pool.push(T(L[i] + L[i + 1] + L[j], 50 + (i * 7 + j * 3) % 41));
  const got = plans([team(pool), team(pool), team(pool)], 'sum');
  assert.equal(got.length, 3);
  got.forEach(sel => { const ids = sel.flatMap(t => t.ids); assert.equal(new Set(ids).size, ids.length); });
});

test('추천 조합 · 커뮤니티 가중치(bias)는 균형 우선에만 쓴다', () => {
  const slots = [team([{ ...T('ABC', 100), bias: 1 }, { ...T('DEF', 95), bias: 1.2 }])];
  assert.equal(names(plans(slots, 'balance')[0]), 'DEF');
  assert.equal(names(plans(slots, 'sum')[0]), 'ABC');
});

test('순위를 매긴 안에서 메인이 다른 안부터 고르고, 모자라면 조합이 다른 안으로 채운다', () => {
  const P = (...t) => t.map(x => ({ ids: x.split('') }));
  const ranked = [P('ABC', 'DEF'), P('DEF', 'ABC'), P('ABX', 'DEF'), P('MNO', 'DEF')];
  assert.deepEqual(distinctPlans(ranked, 2).map(names), ['ABC DEF', 'MNO DEF']);
  assert.deepEqual(distinctPlans(ranked, 3).map(names), ['ABC DEF', 'ABX DEF', 'MNO DEF']); // 순위 순서 유지, 자리만 바꾼 안은 제외
});
