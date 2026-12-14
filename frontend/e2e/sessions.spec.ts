import './diagnostics';
import {test,expect} from '@playwright/test';
import {registerVerified,login,emailToken,password} from './helpers';

test('E2E-02 password recovery rejects the old password',async({page,request})=>{
 // Real email delivery and authentication; HTTP is never intercepted.
 const email=await registerVerified(page,request);
 await login(page,email);
 await page.goto('/forgot-password');
 await page.getByLabel('email',{exact:true}).fill(email);
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('status')).toContainText('email');
 const token=await emailToken(request,email,'reset-password');
 await page.goto('/reset-password');
 try{await page.evaluate(value=>{window.location.hash='token='+value;},token);}catch{throw new Error('Could not prepare reset action');}
 await page.getByLabel('password',{exact:true}).fill('replacement-student-123');
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('status')).toContainText('Password reset');
 await page.goto('/login');
 await page.getByLabel('email',{exact:true}).fill(email);
 await page.getByLabel('password',{exact:true}).fill(password);
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('main').getByRole('alert')).toContainText('Invalid email or password');
 await login(page,email,'replacement-student-123');
});

test('E2E-03 revoking another browser session preserves the current one',async({page,request,browser})=>{
 const email=await registerVerified(page,request);
 await login(page,email);
 const initial=await(await page.request.get('/api/v1/users/me/sessions')).json();
 const second=await browser.newContext({baseURL:process.env.E2E_URL});
 try{
  const other=await second.newPage();
  await login(other,email);
  const sessions=await(await page.request.get('/api/v1/users/me/sessions')).json();
  const target=sessions.find((s:{id:string})=>s.id!==initial[0].id).id;
  await page.goto('/dashboard/security');
  await page.getByRole('article',{name:`Session ${target}`}).getByRole('button',{name:'Revoke session'}).click();
  await expect(page.getByRole('article',{name:`Session ${target}`})).toHaveCount(0);
  // Immediate means the next protected request/reload, not a server-push logout.
  expect((await other.request.get('/api/v1/users/me')).status()).toBe(401);
  await other.goto('/dashboard/profile');
  await expect(other.getByRole('link',{name:'Sign in',exact:true})).toBeVisible();
  expect((await page.request.get('/api/v1/users/me')).status()).toBe(200);
 }finally{await second.close();}
});

test('E2E-05 switching identities does not retain the previous private profile',async({page,request})=>{
 const first=await registerVerified(page,request,'Alpha');
 await login(page,first);
 await page.goto('/dashboard/profile');
 await expect(page.getByLabel('first name')).toHaveValue('Alpha');
 await page.goto('/dashboard/security');
 await page.getByRole('button',{name:'Log out',exact:true}).click();
 await expect(page).toHaveURL(/login/);
 const second=await registerVerified(page,request,'Beta');
 await login(page,second);
 await page.goto('/dashboard/profile');
 await expect(page.getByLabel('first name')).toHaveValue('Beta');
 const current=await(await page.request.get('/api/v1/users/me')).json();
 expect(current.email===second).toBe(true);
 expect(current.email===first).toBe(false);
 // Real browser cookie inspection supplements, but does not replace, HTTPS tests.
 const cookies=await page.context().cookies();
 for(const name of ['access_token','refresh_token']){
  const cookie=cookies.find(c=>c.name===name);
  expect(cookie?.httpOnly).toBe(true);
  expect(cookie?.sameSite).toBe('Lax');
  expect(cookie?.path).toBe('/');
 }
});
