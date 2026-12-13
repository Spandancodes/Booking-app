import {defineConfig} from '@playwright/test';
if(process.env.E2E_ISOLATED!=='1'||!process.env.E2E_URL||!process.env.E2E_MAILPIT_URL){
 throw new Error('Run E2E only against compose.test.yaml: E2E_ISOLATED=1, E2E_URL and E2E_MAILPIT_URL are required.');
}
export default defineConfig({testDir:'e2e',workers:1,reporter:process.env.CI?[["line"],["junit",{outputFile:"/artifacts/browser.xml"}]]:'list',timeout:60000,use:{baseURL:process.env.E2E_URL,trace:'off',screenshot:'off'}});
