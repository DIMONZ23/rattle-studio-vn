const { test } = require('node:test');
const assert = require('node:assert/strict');
test('original Vietnamese and Japanese output', () => {
  assert.ok(process.cwd().includes('Dự án mẫu'));
  process.stdout.write('Đã tải dữ liệu mẫu\n');
  process.stderr.write('Thiếu mục kiểm tra — 確認する\n');
});
