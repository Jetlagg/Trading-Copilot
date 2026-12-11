import { describe, expect, it } from 'vitest';
import {
  analysisErrorMessage,
  direction,
  formatChange,
  formatDate,
  formatPercent,
  formatPrice,
  rsiZone,
  watchlistErrorMessage,
} from './format';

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

describe('rsiZone', () => {
  it.each([
    [70, 'overbought'],
    [85.2, 'overbought'],
    [69.99, 'neutral'],
    [48.87, 'neutral'],
    [30.01, 'neutral'],
    [30, 'oversold'],
    [12, 'oversold'],
    [null, null],
  ] as const)('%s -> %s', (value, expected) => {
    expect(rsiZone(value)).toBe(expected);
  });
});

describe('analysisErrorMessage', () => {
  it('เลือกข้อความตามสาเหตุ', () => {
    expect(analysisErrorMessage(429)).toContain('ถี่เกินไป');
    expect(analysisErrorMessage(400)).toContain('ยังวิเคราะห์ไม่ได้');
    expect(analysisErrorMessage(502)).toContain('ลองใหม่ภายหลัง');
    expect(analysisErrorMessage(null)).toContain('อินเทอร์เน็ต');
  });
});

describe('watchlistErrorMessage', () => {
  it('ใช้ข้อความจาก API สำหรับ error ฝั่งผู้ใช้', () => {
    expect(watchlistErrorMessage(409, 'PTT.BK อยู่ใน watchlist แล้ว')).toBe('PTT.BK อยู่ใน watchlist แล้ว');
    expect(watchlistErrorMessage(429, 'x')).toContain('ถี่เกินไป');
    expect(watchlistErrorMessage(502, 'internal')).toContain('ลองใหม่ภายหลัง');
    expect(watchlistErrorMessage(null)).toContain('อินเทอร์เน็ต');
  });
});
