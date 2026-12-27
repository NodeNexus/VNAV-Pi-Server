import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ago, bytes, clock, dateAndTime, duration, linkOf, NONE, percent, prefix, rate, ticks, timeTicks } from './format.ts';

test('sizes', () => {
  const cases: [number | null, string][] = [[0, '0 B'], [1023, '1023 B'], [1024, '1.0 KB'], [1536, '1.5 KB'], [1024 * 99.96, '100 KB'], [1024 * 1023.7, '1.0 MB'], [8 * 1024 ** 3, '8.0 GB'], [null, NONE]];
  for (const [value, text] of cases) assert.equal(bytes(value), text);
  assert.equal(rate(2048), '2.0 KB/s');
  assert.equal(rate(null), NONE);
  assert.equal(percent(3.14), '3.1 %');
  assert.equal(percent(42.4), '42 %');
});

test('times', () => {
  assert.equal(duration(42.9), '42 s');
  assert.equal(duration(3599), '59 min');
  assert.equal(duration(7260), '2 h 1 min');
  assert.equal(duration(93_780), '1 day 2 h');
  assert.equal(duration(14 * 86_400), '14 days 0 h');
  assert.deepEqual([10, 300, 7200, 200_000].map((s) => ago(1_000_000 - s, 1_000_000)), ['just now', '5 min ago', '2 h ago', '2 days ago']);
  assert.match(clock(1_800_000_000, true), /^\d\d:\d\d:\d\d$/);
});

test('axis steps are round, start at 0 and cover the highest value', () => {
  assert.deepEqual(ticks(100), [0, 25, 50, 75, 100]);
  assert.deepEqual(ticks(7), [0, 2, 4, 6, 8]);
  assert.deepEqual(ticks(3000, 4, 1024).map((v) => bytes(v)), ['0 B', '1.0 KB', '2.0 KB', '3.0 KB']);
  assert.deepEqual(ticks(0), [0, 0.25, 0.5, 0.75, 1]);
  for (let max = 0.7; max < 1e10; max *= 1.7) {
    for (const unit of [1, 1024]) {
      const found = ticks(max, 4, unit);
      assert.ok(found[0] === 0 && found.at(-1)! >= max * 0.999 && found.length >= 2 && found.length <= 6, `${max} → ${found}`);
    }
  }
});

test('time marks are at full steps', () => {
  const to = Date.UTC(2026, 11, 27, 10, 7) / 1000;
  assert.deepEqual(timeTicks(to - 900, to).map((t) => new Date(t * 1000).getMinutes() % 5), [0, 0, 0]);
  assert.deepEqual(timeTicks(to - 3600, to).map((t) => new Date(t * 1000).getMinutes() % 15), [0, 0, 0, 0]);
  assert.deepEqual(timeTicks(to - 86_400, to).map((t) => new Date(t * 1000).getHours() % 6), [0, 0, 0, 0]);
});

test('dates name the year only if it is another one', () => {
  const today = Date.now() / 1000;
  assert.doesNotMatch(dateAndTime(today), /\d{4}/);
  assert.match(dateAndTime(Date.UTC(2019, 5, 15, 12) / 1000), /2019.*, \d\d:\d\d$/);
  assert.match(dateAndTime(today, true), /, \d\d:\d\d:\d\d$/);
});

test('netmasks', () => {
  assert.deepEqual(['255.255.255.0', '255.255.240.0', '255.255.255.255', '0.0.0.0'].map(prefix), [24, 20, 32, 0]);
});

test('links to services', () => {
  const page = { hostname: '192.168.1.20' }, service = { link: 'auto', host: '127.0.0.1', port: 3000, check: 'http' };
  assert.equal(linkOf(service, page), 'http://192.168.1.20:3000');
  assert.equal(linkOf({ ...service, check: 'https' }, page), 'https://192.168.1.20:3000');
  assert.equal(linkOf({ ...service, host: 'nas.local' }, page), 'http://nas.local:3000');
  assert.equal(linkOf(service, { hostname: 'fd7a::1' }), 'http://[fd7a::1]:3000');
  assert.equal(linkOf(service, { hostname: '[fd7a::1]' }), 'http://[fd7a::1]:3000');
  assert.equal(linkOf({ ...service, link: 'https://home.example/x' }, page), 'https://home.example/x');
  assert.equal(linkOf({ ...service, link: 'none' }, page), null);
});
