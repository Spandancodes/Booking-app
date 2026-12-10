import re
from app.main import app

async def post(client,path,body=None):
    return await client.post('/api/v1'+path,json=body,headers={'X-CSRF-Token':client.cookies.get('csrf_token','')})

async def register_login(client,email='student@example.org',verify_email=True):
    result=await post(client,'/auth/register',{'first_name':'Fictional','last_name':'Student','email':email,'password':'acceptance-password-123'})
    assert result.status_code==202
    if verify_email:
        content=app.state.test_smtp.call_args.args[0].get_content()
        token=re.search(r'#token=(\S+)',content)[1]
        assert (await post(client,'/auth/verify-email',{'token':token})).status_code==200
    assert (await post(client,'/auth/login',{'email':email,'password':'acceptance-password-123'})).status_code==200
