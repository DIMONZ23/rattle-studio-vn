import {test,expect} from '@playwright/test';
import {readFileSync} from 'node:fs';

test('conformance template runs all three real runtimes and flags changed or incorrect source',async({page},testInfo)=>{
  test.setTimeout(180000);
  const workspace='conformance-'+Date.now().toString(36)+'-'+testInfo.retry;
  await page.goto('/');
  await page.locator('#new-template').selectOption('conformance');
  await page.locator('#new-project').fill(workspace);
  await page.locator('#editor .file-toolbar').getByRole('button',{name:'Tạo dự án',exact:true}).click();
  await expect(page.locator('#editor-workspace')).toHaveValue(workspace);
  await expect(page.locator('#editor .file-list button')).toHaveCount(6);
  await page.locator('#conformance-workspace').selectOption(workspace);
  const run=page.getByRole('button',{name:'Đối chiếu 65.536 cặp',exact:true});
  const matched=async()=>{
    await run.click();
    await expect(page.getByTestId('conformance-status')).toHaveText('Khớp toàn bộ miền hữu hạn',{timeout:120000});
    await expect(page.getByTestId('conformance-count')).toHaveText('65536 / 65536');
    await expect(page.getByTestId('conformance-freshness')).toContainText('Khớp tại thời điểm');
  };
  await page.locator('#conformance-language').selectOption('javascript');
  await matched();
  const download=page.waitForEvent('download');
  await page.getByTestId('conformance-export').click();
  const evidence=JSON.parse(readFileSync((await (await download).path())!,'utf8'));
  expect(evidence.evidenceType).toBe('finite-runtime-conformance');
  expect(evidence.result.checkedPairs).toBe(65536);
  expect(evidence.result.mismatches).toBe(0);
  expect(evidence.result.source.sha256).toMatch(/^[0-9a-f]{64}$/);
  expect(evidence.result.modelSourceSha).toBe('75f26a0228c11752bbe32a1ec4a79400f3b89f0266d470920490c0e4ec0bb346');
  await page.locator('#editor .file-list button').filter({hasText:'implementation.mjs'}).click();
  const source=await page.getByTestId('editor-text').inputValue();
  expect(source).toContain('result += 1;');
  await page.getByTestId('editor-text').fill(source.replace('result += 1;','result += 0;'));
  await page.getByTestId('editor-save').click();
  await expect(page.getByTestId('conformance-freshness')).toContainText('Mã nguồn đã đổi');
  await run.click();
  await expect(page.getByTestId('conformance-status')).toHaveText('Không khớp công thức',{timeout:120000});
  await expect(page.getByTestId('conformance-counterexample')).toContainText('a=0, b=1');
  await page.screenshot({path:testInfo.outputPath('conformance-mismatch.png'),fullPage:true});
  await page.getByTestId('editor-text').fill(source);
  await page.getByTestId('editor-save').click();
  await matched();
  for(const language of ['python','csharp']){
    await page.locator('#conformance-language').selectOption(language);
    await expect(page.getByTestId('conformance-status')).toHaveCount(0);
    await matched();
  }
  await page.screenshot({path:testInfo.outputPath('conformance-matched.png'),fullPage:true});
});
