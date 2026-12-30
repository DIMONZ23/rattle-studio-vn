import { defineConfig } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
const root=fileURLToPath(new URL('..', import.meta.url));
const app=process.env.RATTLE_STUDIO_PUBLISH_DIR||resolve(root,'artifacts/studio');
const baseURL='http://127.0.0.1:7228';
export default defineConfig({
  testDir:'./tests', testMatch:'**/*.spec.ts', fullyParallel:false, workers:1, timeout:35000,
  outputDir:resolve(root,'artifacts/ui-tests'), reporter:'line',
  use:{baseURL,channel:'chrome',headless:true,viewport:{width:1440,height:1000},screenshot:'only-on-failure'},
  webServer:{command:`dotnet "${resolve(app,'RattleStudio.Api.dll')}"`,cwd:app,url:baseURL+'/api/health',reuseExistingServer:false,timeout:30000,
    env:{...process.env,RATTLE_STUDIO_WORKSPACE_ROOT:resolve(root,'frontend/tests/fixtures'),RATTLE_STUDIO_PORT:'7228'}}
});
