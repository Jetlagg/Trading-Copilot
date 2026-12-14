import { describe, expect, it } from 'vitest';
import { isSearchable, moveIndex, normalizeQuery } from './search';

describe('normalizeQuery / isSearchable', () => {
  it.each([
    ['  kasi  ', 'kasi', true],
    ['state   street', 'state street', true],
    ['AT&T', 'AT&T', true],
    ['brk-b', 'brk-b', true],
    ['g', 'g', false],
    ['ปตท', 'ปตท', false],
    ['<script>', '<script>', false],
    ['-gulf', '-gulf', false],
    ['a'.repeat(31), 'a'.repeat(31), false],
  ] as const)('%s', (raw, normalized, ok) => {
    expect(normalizeQuery(raw)).toBe(normalized);
    expect(isSearchable(normalizeQuery(raw))).toBe(ok);
  });
});

describe('moveIndex', () => {
  it('วนรอบรายการ', () => {
    expect(moveIndex(-1, 1, 3)).toBe(0);
    expect(moveIndex(-1, -1, 3)).toBe(2);
    expect(moveIndex(2, 1, 3)).toBe(0);
    expect(moveIndex(0, -1, 3)).toBe(2);
    expect(moveIndex(1, 1, 0)).toBe(-1);
  });
});
