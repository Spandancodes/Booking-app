import {test,expect,type Page} from '@playwright/test';
const password='acceptance-student-123';
async function login(page:Page,email:string,secret=password){
 await page.goto('/login');
 await page.getByLabel('email',{exact:true}).fill(email);
 await page.getByLabel('password',{exact:true}).fill(secret);
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page).toHaveURL(/onboarding/);
}
test.beforeEach(async({request})=>{
 await expect.poll(async()=>{try{return(await request.get('/')).status();}catch{return 0;}},{timeout:30000}).toBe(200);
});
test('protected navigation and anonymous API access',async({page,request})=>{
 await page.goto('/dashboard/profile');
 await expect(page.getByRole('link',{name:'Sign in',exact:true})).toBeVisible();
 expect((await request.get('/api/v1/users/me')).status()).toBe(401);
 expect((await request.get('/api/v1/admin/verification-requests')).status()).toBe(401);
});
test('invalid registration and login fail without revealing account existence',async({page})=>{
 await page.goto('/register');
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('alert').first()).toBeVisible();
 await page.goto('/login');
 await page.getByLabel('email',{exact:true}).fill('nonexistent@example.org');
 await page.getByLabel('password',{exact:true}).fill('wrong-password-123');
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('alert')).toContainText('Invalid email or password');
});
test('complete student journey with independent administrator approval',async({page,request,browser})=>{
 const email=`acceptance-${Date.now()}@example.org`;
 await page.goto('/register');
 await page.getByLabel('first name').fill('Fictional');
 await page.getByLabel('last name').fill('Student');
 await page.getByLabel('email',{exact:true}).fill(email);
 await page.getByLabel('password',{exact:true}).fill(password);
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('status')).toContainText('email');
 let messageId='';
 await expect.poll(async()=>{
  const response=await request.get(process.env.E2E_MAILPIT_URL+'/api/v1/messages');
  const inbox=await response.json();
  const message=inbox.messages.find((m:{ID:string;To:{Address:string}[]})=>m.To.some(to=>to.Address===email));
  messageId=message?.ID||'';return !!messageId;
 },{timeout:30000}).toBe(true);
 const message=await(await request.get(process.env.E2E_MAILPIT_URL+'/api/v1/message/'+messageId)).json();
 const token=String(message.Text).match(/#token=(\S+)/)?.[1];
 if(!token)throw new Error('Verification email did not contain an action link');
 // Avoid printing the action token in a failed page.goto trace.
 await page.goto('/verify-email');
 await page.getByLabel('token',{exact:true}).fill(token);
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('status')).toHaveText('Email verified');
 await login(page,email);
 const user=await(await page.request.get('/api/v1/users/me')).json();
 expect((await page.request.get('/api/v1/admin/verification-requests')).status()).toBe(403);
 await page.getByLabel('Search institutions').fill('Acceptance College');
 await page.getByRole('button',{name:'Select Acceptance College',exact:true}).click();
 await page.getByLabel('education level').fill('undergraduate');
 await page.getByLabel('course',{exact:true}).fill('Fictional course');
 await page.getByRole('button',{name:'Request membership'}).click();
 await expect(page.getByRole('status')).toHaveText('Request submitted');
 await expect(page.locator('article').filter({hasText:'pending'})).toBeVisible();
 const admin=await browser.newContext({baseURL:process.env.E2E_URL});
 try{
  const adminPage=await admin.newPage();
  await login(adminPage,'reviewer@example.org','acceptance-reviewer-123');
  await adminPage.goto('/institution/members');
  const select=adminPage.getByLabel('Institution',{exact:true});
  await expect(select.locator('option')).toHaveCount(2);
  await select.selectOption({index:1});
  const member=adminPage.locator('article').filter({hasText:user.id});
  await member.getByRole('button',{name:'Approve',exact:true}).click();
  await expect(member).toContainText('active');
 }finally{await admin.close();}
 await page.goto('/dashboard/security');
 await page.getByRole('button',{name:'Log out',exact:true}).click();
 await expect(page).toHaveURL(/login/);
 await login(page,email);
 await expect(page.locator('article').filter({hasText:'active'})).toBeVisible();
 await page.goto('/dashboard/profile');
 await page.getByLabel('first name').fill('Updated');
 await page.getByRole('button',{name:'Save profile'}).click();
 await expect(page.getByRole('status')).toHaveText('Profile saved');
 await page.reload();
 await expect(page.getByLabel('first name')).toHaveValue('Updated');
 await page.goto('/dashboard/security');
 await page.getByRole('button',{name:'Log out',exact:true}).click();
 await expect(page).toHaveURL(/login/);
 await page.goto('/dashboard/profile');
 await expect(page.getByRole('link',{name:'Sign in',exact:true})).toBeVisible();
 expect((await page.request.get('/api/v1/users/me')).status()).toBe(401);
});
