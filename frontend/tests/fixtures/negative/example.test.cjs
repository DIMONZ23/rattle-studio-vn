const { test } = require('node:test');
const assert = require('node:assert/strict');
test('deliberately invalid demo', () => assert.equal(2 + 2, 5));
