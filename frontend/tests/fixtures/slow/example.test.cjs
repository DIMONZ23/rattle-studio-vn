const { test } = require('node:test');
test('long-running cancellation fixture', async () => new Promise(resolve => setTimeout(resolve, 60_000)));
