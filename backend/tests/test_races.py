"""Concurrency requires real independent transactions, not a mocked repository."""
import asyncio
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select,func
from sqlalchemy.ext.asyncio import AsyncSession
from app.main import app
from app.db.session import Session
from app.db.models import User,EmailVerificationToken,StudentProfile,Membership,AuthIdentity
from tests_support import post

@pytest.mark.parametrize('count,distinct',[(2,False),(6,False),(4,True)],ids=['REG-race-two','REG-race-many','REG-distinct-control'])
async def test_concurrent_registration_invariants(client,monkeypatch,count,distinct):
    # Arrange: a barrier immediately before the real INSERT makes requests overlap.
    # The wrapper forwards the original statement and session unchanged: PostgreSQL
    # still arbitrates uniqueness. A bounded timeout turns a broken setup into failure.
    barrier=asyncio.Barrier(count)
    original=AsyncSession.scalar
    async def synchronized(self,statement,*args,**kwargs):
        if getattr(statement,'is_insert',False) and getattr(getattr(statement,'table',None),'name',None)=='users':
            await asyncio.wait_for(barrier.wait(),10)
        return await original(self,statement,*args,**kwargs)
    monkeypatch.setattr(AsyncSession,'scalar',synchronized)
    async def register(index):
        email=f'race-{index}@example.org' if distinct else ('Race@example.org' if index%2 else 'race@example.org')
        async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as requester:
            return await post(requester,'/auth/register',dict(first_name='Fictional',last_name='Student',email=email,password='acceptance-password-123'))
    # Act: each HTTP request resolves its own database dependency and transaction.
    responses=await asyncio.gather(*(register(i) for i in range(count)))
    # Assert: generic API behavior AND persisted invariants, including orphan checks.
    expected=count if distinct else 1
    assert all(r.status_code==202 for r in responses)
    async with Session() as db:
        users=(await db.scalars(select(User))).all()
        tokens=(await db.scalars(select(EmailVerificationToken))).all()
        assert len(users)==expected and len({u.email for u in users})==expected
        assert all(u.email==u.email.lower() and u.password_hash.startswith('$argon2id$') for u in users)
        assert len(tokens)==expected and {t.user_id for t in tokens}=={u.id for u in users}
        for model in (StudentProfile,Membership,AuthIdentity):
            assert await db.scalar(select(func.count()).select_from(model))==0
    assert app.state.test_smtp.call_count==expected
