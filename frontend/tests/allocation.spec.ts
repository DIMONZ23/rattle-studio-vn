import {test,expect} from '@playwright/test';
const configured=process.env.RATTLE_STUDIO_RATTLE_STAGE==='final'&&Boolean(process.env.RATTLE_STUDIO_RATTLE_ROOT);
test.skip(!configured,'Real Rattle checker must be configured.');
test('priority allocation proof and three runtimes through Studio',async({page},testInfo)=>{
  test.setTimeout(180000);
  const workspace='allocation-'+Date.now().toString(36)+'-'+testInfo.retry;
  await page.goto('/');
  await page.locator('#new-template').selectOption('allocation');
  await page.locator('#new-project').fill(workspace);
  await page.locator('#editor .file-toolbar').getByRole('button',{name:'Tạo dự án',exact:true}).click();
  await expect(page.locator('#editor-workspace')).toHaveValue(workspace);
  await page.locator('#contract-workspace').selectOption(workspace);
  await page.locator('#contract-kind').selectOption('priority-allocation-u8-v1');
  await page.getByTestId('contract-batch-run').click();
  await expect(page.getByTestId('contract-batch-status')).toHaveText('Proof mô hình + runtime khớp',{timeout:150000});
  await expect(page.getByTestId('contract-batch-freshness')).toHaveText('Ba snapshot khớp');
  await expect(page.getByTestId('contract-batch-proof-count')).toHaveText('1');
  const ids=new Set<string>();
  for(const language of ['javascript','python','csharp']){
    const row=page.getByTestId('contract-batch-'+language);
    await expect(row).toContainText('65536 / 65536');
    await expect(row).toContainText('0 sai lệch');
    const id=await row.getByTestId('contract-batch-id').innerText();
    expect(id).toMatch(/^[0-9a-f]{64}$/);
    ids.add(id);
  }
  expect(ids.size).toBe(3);
  await page.locator('#contract-kind').selectOption('iterative-add-u8-v1');
  await expect(page.getByTestId('contract-batch-result')).toHaveCount(0);
});
