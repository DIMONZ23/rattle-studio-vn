import {test,expect} from '@playwright/test';
test('real success, honest proof status',async({page},testInfo)=>{
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Trung tâm kiểm chứng'})).toBeVisible();
  await expect(page.getByTestId('formal-status')).toContainText('Chưa sẵn sàng');
  await page.getByLabel('Workspace tin cậy').selectOption('positive');
  await page.getByLabel('Framework / adapter').selectOption('node-test');
  await page.getByRole('button',{name:'Chạy kiểm thử'}).click();
  await expect(page.getByTestId('job-status')).toHaveText('Đạt',{timeout:20000});
  await expect(page.getByTestId('job-console')).toContainText('valid example');
  await page.screenshot({path:testInfo.outputPath('studio-success.png'),fullPage:true});
});
test('real failing fixture is not marked as passed',async({page},testInfo)=>{
  await page.goto('/');
  await page.getByLabel('Workspace tin cậy').selectOption('negative');
  await page.getByLabel('Framework / adapter').selectOption('node-test');
  await page.getByRole('button',{name:'Chạy kiểm thử'}).click();
  await expect(page.getByTestId('job-status')).toHaveText('Không đạt',{timeout:20000});
  await expect(page.getByTestId('job-console')).toContainText('deliberately invalid demo');
  await page.screenshot({path:testInfo.outputPath('studio-failure.png'),fullPage:true});
});
test('real process cancellation from Studio UI',async({page},testInfo)=>{
  await page.goto('/');
  await page.getByLabel('Workspace tin cậy').selectOption('slow');
  await page.getByLabel('Framework / adapter').selectOption('node-test');
  await page.getByRole('button',{name:'Chạy kiểm thử'}).click();
  await expect(page.getByTestId('job-status')).toHaveText('Đang chạy',{timeout:12000});
  await page.getByRole('button',{name:'Hủy tác vụ'}).click();
  await expect(page.getByTestId('job-status')).toHaveText('Đã hủy',{timeout:15000});
  await page.screenshot({path:testInfo.outputPath('studio-cancelled.png'),fullPage:true});
});
