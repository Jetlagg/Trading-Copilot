import { describe, expect, it } from 'vitest';
import { direction, formatChange, formatDate, formatPercent, formatPrice } from './format';

describe('formatPrice', () => {
  it('แสดงทศนิยม 2 ตำแหน่งและคั่นหลักพัน', () => {
    expect(formatPrice(38.2)).toBe('38.20');
    expect(formatPrice(1234.5)).toBe('1,234.50');
  });

  it('ไม่มีข้อมูลแสดงขีด', () => {
    expect(formatPrice(null)).toBe('–');
  });
});

describe('formatChange / formatPercent', () => {
  it('ใส่เครื่องหมายตามทิศทาง', () => {
    expect(formatChange(1)).toBe('+1.00');
    expect(formatChange(-17.11)).toBe('−17.11');
    expect(formatPercent(-7.81)).toBe('−7.81%');
    expect(formatPercent(2)).toBe('+2.00%');
  });

  it('ไม่เปลี่ยนแปลงไม่มีเครื่องหมาย', () => {
    expect(formatChange(0)).toBe('0.00');
    expect(formatPercent(0)).toBe('0.00%');
  });

  it('ไม่มีข้อมูลแสดงขีด', () => {
    expect(formatChange(null)).toBe('–');
    expect(formatPercent(null)).toBe('–');
  });
});

describe('direction', () => {
  it.each([
    [1, 'up'],
    [-0.1, 'down'],
    [0, 'flat'],
    [null, 'none'],
  ] as const)('%s -> %s', (value, expected) => {
    expect(direction(value)).toBe(expected);
  });
});

describe('formatDate', () => {
  it('แปลงเป็นวันที่ภาษาไทยแบบ ค.ศ.', () => {
    expect(formatDate('2026-12-04')).toBe('4 ธ.ค. 2026');
  });

  it('ค่าว่างหรือผิดรูปแบบแสดงขีด', () => {
    expect(formatDate(null)).toBe('–');
    expect(formatDate('bad')).toBe('–');
  });
});
