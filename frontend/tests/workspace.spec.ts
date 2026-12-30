import {test,expect} from '@playwright/test';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

test('real project and file, two tabs preserve saved revision and stale draft',async({page,context},testInfo)=>{
  const name='editor-'+Date.now().toString(36)+'-'+testInfo.retry;
  const root=process.env.RATTLE_STUDIO_TEST_WORKSPACE;
  if(!root)throw new Error('isolated fixture root is required');
  await page.goto('/');
  await page.getByLabel('Tạo dự án trống').fill(name);
  await page.getByRole('button',{name:'Tạo dự án',exact:true}).click();
  await expect(page.locator('#editor-workspace')).toHaveValue(name);
  await page.getByLabel('Tạo file mới').fill('note.txt');
  await page.getByRole('button',{name:'Tạo bản nháp'}).click();
  await page.getByTestId('editor-text').fill('Nội dung ban đầu');
  await page.getByTestId('editor-save').click();
  await expect(page.getByTestId('editor-message')).toHaveText('Đã lưu vào đĩa.');
  const disk=resolve(root,name,'note.txt');
  expect(readFileSync(disk,'utf8')).toBe('Nội dung ban đầu');

  const other=await context.newPage();
  await other.goto('/');
  await other.locator('#editor-workspace').selectOption(name);
  await other.getByRole('button',{name:'Mở file note.txt'}).click();
  await expect(other.getByTestId('editor-text')).toHaveValue('Nội dung ban đầu');
  await page.getByTestId('editor-text').fill('Bản lưu từ A');
  await page.getByTestId('editor-save').click();
  await expect(page.getByTestId('editor-message')).toHaveText('Đã lưu vào đĩa.');
  await other.getByTestId('editor-text').fill('Bản nháp của B');
  await other.getByTestId('editor-save').click();
  await expect(other.getByTestId('editor-error')).toContainText('Xung đột');
  await expect(other.getByTestId('editor-text')).toHaveValue('Bản nháp của B');
  expect(readFileSync(disk,'utf8')).toBe('Bản lưu từ A');
  await other.screenshot({path:testInfo.outputPath('workspace-conflict.png'),fullPage:true});

  // Explicitly discard stale draft only when the user confirms, then observe an external change.
  other.once('dialog',dialog=>dialog.accept());
  await other.getByRole('button',{name:'Bỏ nháp và tải lại'}).click();
  await expect(other.getByTestId('editor-text')).toHaveValue('Bản lưu từ A');
  writeFileSync(disk,'Thay đổi từ bên ngoài','utf8');
  await other.getByTestId('editor-text').fill('Không ghi đè');
  await other.getByTestId('editor-save').click();
  await expect(other.getByTestId('editor-error')).toContainText('Xung đột');
  expect(readFileSync(disk,'utf8')).toBe('Thay đổi từ bên ngoài');
  await expect(other.getByTestId('editor-text')).toHaveValue('Không ghi đè');
  other.once('dialog',dialog=>dialog.accept());
  await other.getByRole('button',{name:'Bỏ nháp và tải lại'}).click();
  await expect(other.getByTestId('editor-text')).toHaveValue('Thay đổi từ bên ngoài');
  await expect(other.getByTestId('editor-history').locator('li')).toHaveCount(2);
  await other.screenshot({path:testInfo.outputPath('workspace-history.png'),fullPage:true});
});

test('delayed real initial workspace response cannot overwrite newly created project',async({page},testInfo)=>{
  const name='editor-race-'+Date.now().toString(36)+'-'+testInfo.retry;
  let release!:()=>void, captured!:()=>void, delivered!:()=>void;
  const gate=new Promise<void>(r=>{release=r});
  const firstCaptured=new Promise<void>(r=>{captured=r});
  const firstDelivered=new Promise<void>(r=>{delivered=r});
  let first=true;
  await page.route('**/api/workspaces',async route=>{
    if(!first){await route.continue();return}
    first=false;
    const old=await route.fetch(); // Real API response before project creation.
    captured();
    await gate;
    await route.fulfill({response:old});
    delivered();
  });
  try{
    await page.goto('/');
    await firstCaptured;
    await page.getByLabel('Tạo dự án trống').fill(name);
    await page.getByRole('button',{name:'Tạo dự án',exact:true}).click();
    await expect(page.locator('#editor-workspace')).toHaveValue(name);
    release();
    await firstDelivered;
    await expect(page.locator('#editor-workspace')).toHaveValue(name);
    await expect(page.locator('#editor-workspace option').filter({hasText:name})).toHaveCount(1);
    await expect(page.getByRole('button',{name:'Tạo dự án',exact:true})).toBeDisabled();
  }finally{release()}
});
