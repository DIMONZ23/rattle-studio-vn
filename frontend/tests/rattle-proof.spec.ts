import {test,expect} from '@playwright/test';
const configured=process.env.RATTLE_STUDIO_RATTLE_STAGE==='final'&&Boolean(process.env.RATTLE_STUDIO_RATTLE_ROOT);
test.skip(!configured,'Real final Rattle compiler must be configured; no mock.');
const deadline=(Number(process.env.RATTLE_STUDIO_RATTLE_TIMEOUT_SECONDS??'1800')+60)*1000;
test('real Rattle library is checked and hash evidence displayed',async({page},testInfo)=>{
  test.setTimeout(deadline+30000);
  await page.goto('/');
  await expect(page.getByTestId('rattle-engine')).toHaveText('Compiler đã cấu hình',{timeout:30000});
  await expect(page.getByTestId('formal-status')).toContainText('Đã cấu hình Rattle');
  await page.getByLabel('Workspace Rattle').selectOption('rattle-lib-good');
  await page.getByRole('button',{name:'Kiểm chứng Rattle',exact:true}).click();
  await expect(page.getByTestId('rattle-status')).toHaveText('Đã kiểm chứng thư viện',{timeout:deadline});
  await expect(page.locator('#rattle-proof .proof-result')).toContainText(/Theorem: [0-9a-f]{64}/);
  await expect(page.locator('#rattle-proof .proof-result')).toContainText(/Typing: [0-9a-f]{64}/);
  await page.screenshot({path:testInfo.outputPath('rattle-checked.png'),fullPage:true});
});
test('real Rattle counterexample is rejected and original diagnostic visible',async({page},testInfo)=>{
  test.setTimeout(deadline+30000);
  await page.goto('/');
  await expect(page.getByTestId('rattle-engine')).toHaveText('Compiler đã cấu hình',{timeout:30000});
  await page.getByLabel('Workspace Rattle').selectOption('rattle-lib-bad');
  await page.getByRole('button',{name:'Kiểm chứng Rattle',exact:true}).click();
  await expect(page.getByTestId('rattle-status')).toHaveText('Proof bị từ chối',{timeout:deadline});
  await expect(page.locator('.rattle-detail')).toContainText('The hypotheses hold, and the goal fails');
  await expect(page.locator('.rattle-detail')).toContainText('known.args.x');
  await page.screenshot({path:testInfo.outputPath('rattle-rejected.png'),fullPage:true});
});
