import { defineConfig } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { mkdirSync,mkdtempSync,cpSync } from 'node:fs';
const root=fileURLToPath(new URL('..', import.meta.url));
const app=process.env.RATTLE_STUDIO_PUBLISH_DIR || resolve(root,'artifacts/studio');
const port=Number(process.env.RATTLE_STUDIO_UI_TEST_PORT || '7228');
if(!Number.isInteger(port)||port<1024||port>65535)throw new Error('Invalid RATTLE_STUDIO_UI_TEST_PORT');
const baseURL='http://127.0.0.1:'+port;
if(!process.env.RATTLE_STUDIO_TEST_WORKSPACE){
  const artifacts=resolve(root,'artifacts');
  mkdirSync(artifacts,{recursive:true});
  const isolated=mkdtempSync(resolve(artifacts,'ui-fixtures-'));
  cpSync(resolve(root,'frontend/tests/fixtures'),isolated,{recursive:true});
  process.env.RATTLE_STUDIO_TEST_WORKSPACE=isolated;
}
export default defineConfig({
  testDir:'./tests', testMatch:'**/*.spec.ts', fullyParallel:false, workers:1, timeout:60000,
  outputDir:resolve(root,'artifacts/ui-tests'), reporter:'line',
  use:{baseURL,channel:'chrome',headless:true,viewport:{width:1440,height:1000},screenshot:'only-on-failure'},
  webServer:{command:`dotnet "${resolve(app,'RattleStudio.Api.dll')}"`,cwd:app,url:baseURL+'/api/health',reuseExistingServer:false,timeout:30000,
    env:{...process.env,RATTLE_STUDIO_WORKSPACE_ROOT:process.env.RATTLE_STUDIO_TEST_WORKSPACE!,RATTLE_STUDIO_PORT:String(port)}}
});
