import {test,expect} from '@playwright/test';
const configured=Boolean(process.env.RATTLE_STUDIO_ANTT_EXECUTABLE);
test.skip(!configured,'Real AnTT executable must be configured; no mock.');
test('real AnTT accepted proof through Studio UI',async({page})=>{
  await page.goto('/');
  await expect(page.getByTestId('antt-engine')).toHaveText('AnTT đã kết nối',{timeout:15000});
  await page.getByLabel('Workspace AnTT').selectOption('antt-example');
  await page.getByLabel('Tệp proof tương đối').fill('Lib.antt');
  await page.getByRole('button',{name:'Kiểm chứng AnTT'}).click();
  await expect(page.getByTestId('proof-status')).toHaveText('Được AnTT chấp nhận',{timeout:20000});
  await expect(page.getByTestId('formal-status')).toContainText(process.env.RATTLE_STUDIO_RATTLE_STAGE==='final'?'Đã cấu hình Rattle':'Chưa sẵn sàng',{timeout:20000});
});
test('real AnTT rejects invalid proof and displays diagnostic',async({page})=>{
  await page.goto('/');
  await expect(page.getByTestId('antt-engine')).toHaveText('AnTT đã kết nối',{timeout:15000});
  await page.getByLabel('Workspace AnTT').selectOption('antt-example-bad');
  await page.getByLabel('Tệp proof tương đối').fill('Lib.antt');
  await page.getByRole('button',{name:'Kiểm chứng AnTT'}).click();
  await expect(page.getByTestId('proof-status')).toHaveText('Bị AnTT từ chối',{timeout:20000});
  await expect(page.getByText('TypeMismatch · 2:16')).toBeVisible();
});
