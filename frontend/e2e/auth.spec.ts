import {test,expect} from '@playwright/test';
test('protected navigation requires authentication',async({page})=>{
 await page.goto('/dashboard');
 await expect(page.getByRole('link',{name:'Sign in',exact:true})).toBeVisible();
});
test('registration uses the real API',async({page})=>{
 await page.goto('/register');
 await page.getByLabel('first name').fill('Fictional');
 await page.getByLabel('last name').fill('Student');
 await page.getByLabel('email',{exact:true}).fill(`student-${Date.now()}@example.org`);
 await page.getByLabel('password',{exact:true}).fill('e2e-password-1234');
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('status')).toContainText('email');
});

test('student verifies email, logs in, edits profile and requests membership',async({page,request})=>{
 test.skip(!process.env.E2E_MAILPIT_URL,'Requires an isolated app/test database and reachable Mailpit');
 const email=`student-flow-${Date.now()}@example.org`;
 await page.goto('/register');
 await page.getByLabel('first name').fill('Fictional');
 await page.getByLabel('last name').fill('Student');
 await page.getByLabel('email',{exact:true}).fill(email);
 await page.getByLabel('password',{exact:true}).fill('e2e-password-1234');
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('status')).toContainText('email');
 let messageId='';
 await expect.poll(async()=>{
  const inbox=await request.get(process.env.E2E_MAILPIT_URL+'/api/v1/messages');
  const body=await inbox.json();
  const message=body.messages.find((m:{ID:string;To:{Address:string}[]})=>m.To.some(to=>to.Address===email));
  messageId=message?.ID||'';return !!messageId;
 },{timeout:30000}).toBe(true);
 const message=await (await request.get(process.env.E2E_MAILPIT_URL+'/api/v1/message/'+messageId)).json();
 const link=String(message.Text).match(/https?:\/\/\S+\/verify-email#token=\S+/)?.[0];
 expect(link).toBeTruthy();
 const token=new URL(link!).hash;
 await page.goto('/verify-email'+token);
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('status')).toHaveText('Email verified');
 await page.goto('/login');
 await page.getByLabel('email',{exact:true}).fill(email);
 await page.getByLabel('password',{exact:true}).fill('e2e-password-1234');
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page).toHaveURL(/onboarding/);
 await page.goto('/dashboard/profile');
 await page.getByLabel('first name').fill('Updated');
 await page.getByRole('button',{name:'Save profile'}).click();
 await expect(page.getByRole('status')).toHaveText('Profile saved');
 await page.goto('/onboarding');
 await page.getByRole('button',{name:/Select /}).first().click();
 await page.getByLabel('education level').fill('undergraduate');
 await page.getByRole('button',{name:'Request membership'}).click();
 await expect(page.getByRole('status')).toHaveText('Request submitted');
 await page.goto('/dashboard');
 await expect(page.getByRole('heading',{name:'Your dashboard'})).toBeVisible();
});
