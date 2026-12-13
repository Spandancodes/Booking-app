import {expect,type Page,type APIRequestContext} from '@playwright/test';
import {randomUUID} from 'node:crypto';
export const password='acceptance-student-123';
export async function login(page:Page,email:string,secret=password){
 await page.goto('/login');
 await page.getByLabel('email',{exact:true}).fill(email);
 await page.getByLabel('password',{exact:true}).fill(secret);
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page).toHaveURL(/onboarding/);
}
export async function emailToken(request:APIRequestContext,email:string,action='verify-email'){
 let id='';
 await expect.poll(async()=>{
  const inbox=await(await request.get(process.env.E2E_MAILPIT_URL+'/api/v1/messages')).json();
  id=inbox.messages.find((m:{ID:string;To:{Address:string}[]})=>m.To.some(to=>to.Address===email))?.ID||'';
  if(!id)return false;
  const message=await(await request.get(process.env.E2E_MAILPIT_URL+'/api/v1/message/'+id)).json();
  return String(message.Text).includes('/'+action+'#token=');
 },{timeout:30000}).toBe(true);
 const message=await(await request.get(process.env.E2E_MAILPIT_URL+'/api/v1/message/'+id)).json();
 const token=String(message.Text).match(/#token=(\S+)/)?.[1];
 if(!token)throw new Error('Expected account-action email');
 return token;
}
export async function registerVerified(page:Page,request:APIRequestContext,name='Fictional'){
 const email=`lab-${randomUUID()}@example.org`;
 await page.goto('/register');
 await page.getByLabel('first name').fill(name);
 await page.getByLabel('last name').fill('Student');
 await page.getByLabel('email',{exact:true}).fill(email);
 await page.getByLabel('password',{exact:true}).fill(password);
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('status')).toContainText('email');
 const token=await emailToken(request,email);
 await page.goto('/verify-email');
 try{await page.getByLabel('token',{exact:true}).fill(token);}catch{throw new Error('Could not enter verification action');}
 await page.getByRole('button',{name:'Continue'}).click();
 await expect(page.getByRole('status')).toHaveText('Email verified');
 return email;
}
