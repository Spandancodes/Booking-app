# Practical software engineering testing laboratory

Read [test-strategy.md](test-strategy.md) first. These examples are canonical executable repository code, not pseudocode. Run the referenced file in place; relative imports resolve in its original location. Database examples reuse the complete fixtures/helper implementations included once in the appendix. Expected output below is an expectation; “actual result” states what really ran.

## Foundations

Arrange–Act–Assert separates prerequisites, stimulus and evidence. An assertion is an executable business claim; HTTP status alone rarely proves data integrity. Fixtures prepare repeatable resources; session scope is appropriate for one migration baseline, while function scope isolates identities/data. A mock substitutes an external boundary; injecting fake permission answers would erase the very risk a tenancy test is meant to exercise.

Parametrization turns a decision table into named variants. Asynchronous tasks can overlap; separate DB sessions are essential because one connection cannot represent competing transactions. PostgreSQL transactions atomically commit/rollback groups of writes, while constraints defend invariants even when API checks race. Row-level locks serialize conflicting updates; they are not equivalent to a process-local Python lock.

Authentication answers who is making the request; authorization decides whether that identity may perform this operation on this institution. Browser contexts isolate cookies/storage, unlike two tabs sharing one context. Regression tests protect a known behavior from reappearing; TDD means first observing a focused failing test before implementing a fix. The temporary mutation demonstration is not a claim that all existing code was developed with TDD.

Coverage measures code observed during a run, not correctness or absence of missing requirements. Reliable tests use isolated records, bounded barriers, explicit positive controls and condition-based waiting. A flaky race can pass by accidental scheduling; a barrier must target the contested operation without replacing it. Never hide real errors using blanket retries or sleeps.

Hashing is one-way verification: Argon2id stores a salted digest without a decryption key. Encryption is reversible with a key and is not the password-storage mechanism here. A JWT signature authenticates claims; it does not encrypt them, so private profile data must not be embedded in the token.

## Experiment 1: Password hashing and policy boundaries

1. **Experiment title:** Password hashing and policy boundaries.
2. **Learning objective:** Distinguish hashing from encryption and partition credential inputs.
3. **Engineering concept:** One-way Argon2id hashing, salts and boundary analysis.
4. **Business requirement:** Passwords must verify safely without storing plaintext.
5. **Potential failure:** Equal passwords reveal equality, corrupted hashes crash login or off-by-one lengths pass.
6. **Framework and reasoning:** Pytest unit tests use the real hasher and schemas without a DB.
7. **Application files/functions:** backend/app/core/security.py: verify/hasher; auth.schemas.Password. Canonical example: [backend/tests/unit/test_crypto_policy.py](../backend/tests/unit/test_crypto_policy.py).
8. **Test case design:** Salt two equal passwords; test malformed encodings and 11/12/128/129 boundaries.
9. **Prerequisites/fixtures:** Unit environment only; no application engine or PostgreSQL.
10. **Complete test implementation:**

```python
"""Fast tests: real Argon2 and schemas, no HTTP client or PostgreSQL connection."""
import pytest
from pydantic import ValidationError
from app.core.security import hasher, verify, digest, opaque
from app.modules.auth.schemas import Password, Register
from app.modules.institutions.schemas import Enrollment


def test_password_salts_and_plaintext_exclusion():
    # Engineering concept: hashing is one-way; random salts prevent equal passwords
    # from producing equal stored values. This does not test PostgreSQL persistence.
    password = "laboratory-password-123"
    # Arrange / Act: use the real application hasher twice, never a stub.
    first, second = hasher.hash(password), hasher.hash(password)
    # Assert: salting changes storage without changing successful verification.
    assert first.startswith("$argon2id$")
    assert first != second
    assert password not in first and password not in second
    assert verify(password, first) and verify(password, second)


def test_wrong_password_with_valid_hash():
    assert not verify("wrong", hasher.hash("laboratory-password-123"))


@pytest.mark.parametrize("stored", [
    None, "", "not-a-hash", "$argon2id$broken", "méformed",
    pytest.param("laboratory-password-123", id="matching-plaintext"),
])
def test_malformed_password_hash_fails_closed(stored):
    # Corrupted/OAuth-only records must reject credentials, not crash authentication.
    assert verify("laboratory-password-123", stored) is False


@pytest.mark.parametrize("length,valid", [(11,False),(12,True),(128,True),(129,False)])
def test_password_length_boundaries(length, valid):
    # Boundary value analysis isolates length while retaining letters and digits.
    value = "a" * (length - 1) + "1"
    if valid:
        assert Password(password=value).password == value
    else:
        with pytest.raises(ValidationError):
            Password(password=value)


@pytest.mark.parametrize("value", ["a"*12, "1"*12, " "*12])
def test_password_equivalence_partitions(value):
    with pytest.raises(ValidationError):
        Password(password=value)


@pytest.mark.parametrize("year,valid", [(1999,False),(2000,True),(2150,True),(2151,False)])
def test_graduation_year_boundaries(year, valid):
    # Test the actual academic schema; no birth-date input policy is invented.
    body = dict(education_level="undergraduate",graduation_year=year)
    if valid:
        assert Enrollment(**body).graduation_year == year
    else:
        with pytest.raises(ValidationError):
            Enrollment(**body)


def test_random_tokens_have_stable_nonplaintext_digests():
    first, second = opaque(), opaque()
    assert first != second
    assert digest(first) == digest(first)
    assert len(digest(first)) == 64 and digest(first) != digest(second)
    assert first not in digest(first)
```

11. **Important blocks:** Arrange prepares unit environment only; no application engine or postgresql. Act triggers the actual behavior described above. Assertions inspect the application-specific result, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
cd backend && uv run pytest tests/unit/test_crypto_policy.py -q
```

13. **Expected output:** Each accepted partition passes; each rejected partition raises the documented validation error.
14. **Actual execution result:** Passed within the 44-case backend unit suite. See Experiment 12 for the original failure.
15. **Debugging procedure:** Check installed Python environment, then distinguish validation failure from hash parser failure.
16. **Limitations/related tests:** These tests do not prove persisted storage; API tests inspect PostgreSQL password_hash. See the source catalog and acceptance report for related coverage.

## Experiment 2: JWT identity and controlled time

1. **Experiment title:** JWT identity and controlled time.
2. **Learning objective:** Verify identity/session binding and fail closed on malformed claims.
3. **Engineering concept:** Cryptographic authentication, claim validation, clock injection.
4. **Business requirement:** Access tokens must be signed, unexpired and contain valid identifiers.
5. **Potential failure:** Tampered/expired JWT or list-valued session claim bypasses checks or causes 500.
6. **Framework and reasoning:** Pure Pytest uses real PyJWT; only the clock is controlled.
7. **Application files/functions:** security.access/decode_access and dependencies.auth.current. Canonical example: [backend/tests/unit/test_jwt.py](../backend/tests/unit/test_jwt.py).
8. **Test case design:** Valid token, missing claims, wrong signature/type, tampering and expiry.
9. **Prerequisites/fixtures:** clock/claims fixtures are included in the complete implementation.
10. **Complete test implementation:**

```python
"""Claim policy tests use a controlled clock, never a real token-expiry sleep."""
import base64
import json
import uuid
from datetime import datetime, timezone, timedelta
import jwt
import pytest
from app.core import security
from app.core.config import settings

@pytest.fixture
def clock(monkeypatch):
    fixed = datetime(2030,1,1,tzinfo=timezone.utc)
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed if tz else fixed.replace(tzinfo=None)
    fixed = FrozenDatetime(2030,1,1,tzinfo=timezone.utc)
    # Preserve datetime isinstance checks used by JWT encoding as well as decoding.
    # Both producer and verifier see the same clock. We test our helper, not wall time.
    monkeypatch.setattr(security,"now",lambda:fixed)
    monkeypatch.setattr(jwt.api_jwt,"datetime",FrozenDatetime)
    return fixed

@pytest.fixture
def claims(clock):
    return {"sub":str(uuid.uuid4()),"sid":str(uuid.uuid4()),"type":"access",
            "iat":clock,"exp":clock+timedelta(minutes=10)}

def signed(claims, secret=None):
    return jwt.encode(claims,secret or settings().jwt_secret,algorithm="HS256")


def test_generated_access_token_claims(clock):
    # Arrange: fictional UUIDs. Act: the actual token producer and decoder.
    user,session=uuid.uuid4(),uuid.uuid4()
    decoded=security.decode_access(security.access(user,session))
    # Assert: identity/session binding, type and configured lifetime are preserved.
    assert decoded["sub"]==str(user) and decoded["sid"]==str(session)
    assert decoded["type"]=="access"
    assert decoded["exp"]-decoded["iat"]==settings().jwt_access_token_expire_minutes*60


def test_expired_token_rejected(claims,clock):
    claims["exp"]=clock-timedelta(seconds=1)
    with pytest.raises(jwt.ExpiredSignatureError):
        security.decode_access(signed(claims))


def test_invalid_signature_rejected(claims):
    with pytest.raises(jwt.InvalidSignatureError):
        security.decode_access(signed(claims,"different-test-only-secret-at-least-32-characters"))


def test_payload_tampering_rejected(claims):
    token=signed(claims).split(".")
    payload=json.loads(base64.urlsafe_b64decode(token[1]+"=="))
    payload["sub"]=str(uuid.uuid4())
    token[1]=base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    with pytest.raises(jwt.InvalidSignatureError):
        security.decode_access(".".join(token))


@pytest.mark.parametrize("missing",["sub","sid","type","exp"])
def test_required_claims_rejected(claims,missing):
    del claims[missing]
    with pytest.raises(jwt.MissingRequiredClaimError):
        security.decode_access(signed(claims))


@pytest.mark.parametrize("field,value",[("sub",[]),("sid",{}),("sid",None),("sub","not-uuid"),("type","refresh")])
def test_malformed_claims_rejected_safely(claims,field,value):
    # Regression: signed dict/list session identifiers used to escape as HTTP 500.
    claims[field]=value
    with pytest.raises(jwt.InvalidTokenError):
        security.decode_access(signed(claims))
```

11. **Important blocks:** Arrange prepares clock/claims fixtures are included in the complete implementation. Act triggers the actual behavior described above. Assertions inspect the application-specific result, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
cd backend && uv run pytest tests/unit/test_jwt.py -q
```

13. **Expected output:** All valid cases decode; every invalid case raises a specific JWT validation error.
14. **Actual execution result:** Passed in the backend unit suite.
15. **Debugging procedure:** Check which claim failed; never print the encoded token or JWT secret.
16. **Limitations/related tests:** Issuer/audience are not configured; database session revocation is tested separately. See the source catalog and acceptance report for related coverage.

## Experiment 3: Concurrent registration

1. **Experiment title:** Concurrent registration.
2. **Learning objective:** Reproduce competing inserts and prove database uniqueness.
3. **Engineering concept:** Asynchronous races, unique constraints and transaction boundaries.
4. **Business requirement:** One normalized account must exist for duplicate concurrent registration.
5. **Potential failure:** Requests both see an available email and insert duplicate accounts or orphan tokens.
6. **Framework and reasoning:** HTTPX/asyncio with real PostgreSQL; independent requests/sessions.
7. **Application files/functions:** auth.router.register; users.models.User. Canonical example: [backend/tests/test_races.py](../backend/tests/test_races.py).
8. **Test case design:** Synchronize before real INSERT; two/many capitalization variants plus distinct-email control.
9. **Prerequisites/fixtures:** client fixture migrates/cleans DB; AsyncMock substitutes SMTP only.
10. **Complete test implementation:**

```python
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
```

11. **Important blocks:** Arrange prepares client fixture migrates/cleans db; asyncmock substitutes smtp only. Act triggers the actual behavior described above. Assertions inspect database rows and HTTP outcomes, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
./scripts/test-acceptance.sh --category concurrency
```

13. **Expected output:** All duplicate requests return generic 202; DB count is one; distinct control creates distinct users.
14. **Actual execution result:** All three synchronized registration variants passed on PostgreSQL.
15. **Debugging procedure:** A barrier timeout is setup failure; SQLSTATE/row counts diagnose DB behavior. Do not weaken uniqueness.
16. **Limitations/related tests:** The wrapper only synchronizes real SQL. It does not mock away the contested insert. See the source catalog and acceptance report for related coverage.

## Experiment 4: Replay and selective session revocation

1. **Experiment title:** Replay and selective session revocation.
2. **Learning objective:** Separate session families and immediately revoked access.
3. **Engineering concept:** Session lifecycle, rotating credentials and replay containment.
4. **Business requirement:** A replayed family dies while independent sessions remain valid.
5. **Potential failure:** Global revocation damages unrelated sessions, or a successor survives replay.
6. **Framework and reasoning:** API security integration with immutable cookies and real DB state.
7. **Application files/functions:** auth.router.refresh; auth.service.lock_user/revoke; dependencies.current. Canonical example: [backend/tests/test_sessions.py](../backend/tests/test_sessions.py).
8. **Test case design:** Two same-user sessions and another user; replay old snapshot, then test every survivor.
9. **Prerequisites/fixtures:** client/register_login; each HTTPX client owns a separate cookie jar.
10. **Complete test implementation:**

```python
from httpx import AsyncClient,ASGITransport
from sqlalchemy import select
from app.main import app
from app.db.session import Session
from app.db.models import RefreshToken,User
from app.core.security import digest
from tests_support import post,register_login

async def test_replay_does_not_revoke_unrelated_families(client):
    # Arrange: two sessions for one user and one session for another user.
    # Authentication and token rotation are real; only SMTP delivery is substituted.
    await register_login(client)
    old=dict(client.cookies)
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as second, AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as other:
        assert (await post(second,'/auth/login',{'email':'student@example.org','password':'acceptance-password-123'})).status_code==200
        await register_login(other,email='other@example.org')
        assert (await post(client,'/auth/refresh')).status_code==200
        # Act: replay an immutable pre-rotation cookie snapshot in a separate client.
        async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test',cookies=old) as replay:
            assert (await post(replay,'/auth/refresh')).status_code==401
        # Assert: newest successor is invalid, independent families still work.
        assert (await client.get('/api/v1/users/me')).status_code==401
        assert (await second.get('/api/v1/users/me')).status_code==200
        assert (await post(second,'/auth/refresh')).status_code==200
        assert (await other.get('/api/v1/users/me')).status_code==200
        async with Session() as db:
            ancestor=await db.scalar(select(RefreshToken).where(RefreshToken.token_hash==digest(old['refresh_token'])))
            rows=(await db.scalars(select(RefreshToken))).all()
            affected=[r for r in rows if r.family_id==ancestor.family_id]
            assert len(affected)==2 and all(r.revoked_at for r in affected)
            assert all(not r.revoked_at for r in rows if r.family_id!=ancestor.family_id)
            assert all(r.token_hash not in (old['refresh_token'],client.cookies.get('refresh_token')) for r in rows)

async def test_selective_revocation_preserves_current_session(client):
    await register_login(client)
    initial=(await client.get('/api/v1/users/me/sessions')).json()
    assert len(initial)==1
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as second:
        await post(second,'/auth/login',{'email':'student@example.org','password':'acceptance-password-123'})
        sessions=(await client.get('/api/v1/users/me/sessions')).json()
        target=next(row['id'] for row in sessions if row['id']!=initial[0]['id'])
        # Act: revoke only the second family from the first session.
        response=await client.delete('/api/v1/users/me/sessions/'+target,headers={'X-CSRF-Token':client.cookies['csrf_token']})
        assert response.status_code==200
        # DB-backed JWT validation guarantees immediate denial, not just refresh denial.
        assert (await second.get('/api/v1/users/me')).status_code==401
        assert (await post(second,'/auth/refresh')).status_code==401
        assert (await client.get('/api/v1/users/me')).status_code==200
        assert len((await client.get('/api/v1/users/me/sessions')).json())==1
```

11. **Important blocks:** Arrange prepares client/register_login; each httpx client owns a separate cookie jar. Act triggers the actual behavior described above. Assertions inspect database rows and HTTP outcomes, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm backend-tests pytest tests/test_sessions.py -q
```

13. **Expected output:** Affected family returns 401; unrelated sessions return 200; revoked JWT access also returns 401.
14. **Actual execution result:** Both replay and selective revocation cases passed on PostgreSQL.
15. **Debugging procedure:** Inspect only session IDs, family IDs and revoked_at; never raw token values.
16. **Limitations/related tests:** A refresh-only design would not immediately invalidate JWTs; this application additionally checks the session row. See the source catalog and acceptance report for related coverage.

## Experiment 5: Institution permission decision table

1. **Experiment title:** Institution permission decision table.
2. **Learning objective:** Prove positive and negative authorization with tenant isolation.
3. **Engineering concept:** RBAC, resource ownership and decision tables.
4. **Business requirement:** Only authorized actors may mutate the target institution.
5. **Potential failure:** An organizer/student or another tenant admin escalates privilege.
6. **Framework and reasoning:** PostgreSQL integration exercises actual permission joins, not fake roles.
7. **Application files/functions:** dependencies.auth.authorize; institutions.router.approve. Canonical example: [backend/tests/test_decisions.py](../backend/tests/test_decisions.py).
8. **Test case design:** Parameterize actor with expected status; compare membership, role and audit state.
9. **Prerequisites/fixtures:** Shared tenants fixture creates two schools and independent fictional actors.
10. **Complete test implementation:**

```python
import asyncio
import pytest
from sqlalchemy import select,func
from app.db.session import Session
from app.db.models import Membership,MembershipRole,AuditLog,Role,User
from tests_support import post

@pytest.mark.parametrize('actor,expected',[
    ('admin',200),('platform',200),('student',403),('organizer',403),('other_admin',403),('other_student',403)
])
async def test_permission_decision_table(client,tenants,actor,expected):
    # Arrange: two institutions, independent actors, real catalog permissions.
    await post(client,'/auth/login',{'email':actor+'@example.org','password':'tenancy-password-123'})
    async with Session() as db:
        before=(await db.get(Membership,tenants['student'])).status
        roles=await db.scalar(select(func.count()).select_from(MembershipRole))
        audits=await db.scalar(select(func.count()).select_from(AuditLog))
    # Act: guessed target IDs must never bypass institution-scoped authorization.
    result=await post(client,f"/memberships/{tenants['student']}/approve")
    assert result.status_code==expected
    # Assert: positive controls prevent a suite that 'passes' by denying everyone.
    async with Session() as db:
        state=(await db.get(Membership,tenants['student'])).status
        assert state==('active' if expected==200 else before)
        assert await db.scalar(select(func.count()).select_from(MembershipRole))==roles
        assert await db.scalar(select(func.count()).select_from(AuditLog))==audits+(1 if expected==200 else 0)
    if expected==403:
        assert 'student@example.org' not in result.text and 'tenancy-password-123' not in result.text
```

11. **Important blocks:** Arrange prepares shared tenants fixture creates two schools and independent fictional actors. Act triggers the actual behavior described above. Assertions inspect database rows and HTTP outcomes, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm backend-tests pytest tests/test_decisions.py::test_permission_decision_table -q
```

13. **Expected output:** Own admin/platform succeeds; others deny without database or audit side effects.
14. **Actual execution result:** All six actor variants passed.
15. **Debugging procedure:** First run the positive control. If everyone denies, check migration role catalog before authorization logic.
16. **Limitations/related tests:** UI hiding is not security; no additional authority is inferred from token/UI claims. See the source catalog and acceptance report for related coverage.

## Experiment 6: Competing membership decisions

1. **Experiment title:** Competing membership decisions.
2. **Learning objective:** Model legal transitions and serialize simultaneous decisions.
3. **Engineering concept:** State machines, row locks and audit invariants.
4. **Business requirement:** A pending membership gets one final authorized decision.
5. **Potential failure:** Approve and reject both succeed or write inconsistent audit history.
6. **Framework and reasoning:** asyncio integration with a barrier before the real membership row lock.
7. **Application files/functions:** institutions.router.get_membership/approve/reject. Canonical example: [backend/tests/test_decisions.py](../backend/tests/test_decisions.py).
8. **Test case design:** Race approve/reject; assert 200/409, one final status and one matching audit event.
9. **Prerequisites/fixtures:** client/tenants fixtures; real PostgreSQL lock behavior.
10. **Complete test implementation:**

```python
import asyncio
import pytest
from sqlalchemy import select,func
from app.db.session import Session
from app.db.models import Membership,MembershipRole,AuditLog,Role,User
from tests_support import post

async def test_concurrent_membership_decisions_are_atomic(client,tenants,monkeypatch):
    from httpx import AsyncClient,ASGITransport
    from app.main import app
    from app.modules.institutions import router as module
    await post(client,'/auth/login',{'email':'admin@example.org','password':'tenancy-password-123'})
    # Both requests reach the real row-lock acquisition; no status/DB result is mocked.
    gate=asyncio.Barrier(2)
    original=module.get_membership
    async def synchronized(*args):
        await asyncio.wait_for(gate.wait(),10)
        return await original(*args)
    monkeypatch.setattr(module,'get_membership',synchronized)
    async def decide(verb):
        async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test',cookies=dict(client.cookies)) as c:
            return verb,await post(c,f"/memberships/{tenants['student']}/{verb}")
    results=await asyncio.gather(decide('approve'),decide('reject'))
    assert sorted(response.status_code for _,response in results)==[200,409]
    winner=next(verb for verb,response in results if response.status_code==200)
    async with Session() as db:
        row=await db.get(Membership,tenants['student'])
        assert row.status==('active' if winner=='approve' else 'rejected')
        logs=(await db.scalars(select(AuditLog).where(AuditLog.resource_id==row.id))).all()
        assert len(logs)==1 and logs[0].action==('membership.approved' if winner=='approve' else 'membership.rejected')
```

11. **Important blocks:** Arrange prepares client/tenants fixtures; real postgresql lock behavior. Act triggers the actual behavior described above. Assertions inspect database rows and HTTP outcomes, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm backend-tests pytest tests/test_decisions.py::test_concurrent_membership_decisions_are_atomic -q
```

13. **Expected output:** One request succeeds and one conflicts; final state and audit agree.
14. **Actual execution result:** Passed. One decision committed and one returned 409.
15. **Debugging procedure:** Check barrier timeout versus lock/statement timeout; verify transaction commit occurs before response.
16. **Limitations/related tests:** No revoke endpoint is added; revoked-membership permission removal is tested by controlled fixture state. See the source catalog and acceptance report for related coverage.

## Experiment 7: CSRF and browser boundaries

1. **Experiment title:** CSRF and browser boundaries.
2. **Learning objective:** Distinguish CSRF from CORS and XSS and verify rejected writes.
3. **Engineering concept:** Browser cookie security and defense in depth.
4. **Business requirement:** Cookies alone must not authorize a forged state-changing request.
5. **Potential failure:** A foreign origin or missing CSRF header changes private profile fields.
6. **Framework and reasoning:** HTTPX isolates server checks; E2E-04 separately exercises real browser origin enforcement.
7. **Application files/functions:** main.security; api client CSRF header. Canonical example: [backend/tests/test_api_contracts.py](../backend/tests/test_api_contracts.py).
8. **Test case design:** Missing/tampered/foreign-origin requests, unchanged profile after each, then valid positive control.
9. **Prerequisites/fixtures:** Real signed client via register_login; only SMTP mocked.
10. **Complete test implementation:**

```python
import pytest
import jwt
from datetime import timedelta
from sqlalchemy import select,func
from app.db.session import Session
from app.db.models import User,EmailVerificationToken,RefreshToken
from app.core.security import now,verify
from app.core.config import settings
from tests_support import post,register_login

async def test_rejected_csrf_does_not_mutate_profile(client):
    await register_login(client)
    before=(await client.get('/api/v1/users/me')).json()
    for headers in [{},{'X-CSRF-Token':'tampered'},{'X-CSRF-Token':client.cookies['csrf_token'],'Origin':'https://attacker.invalid'}]:
        response=await client.patch('/api/v1/users/me',json={'first_name':'Attacker','last_name':'Changed'},headers=headers)
        assert response.status_code==403
        assert (await client.get('/api/v1/users/me')).json()==before
    # A positive control proves that rejection was CSRF-specific, not a dead route.
    assert (await client.patch('/api/v1/users/me',json={'first_name':'Updated','last_name':'Student'},headers={'X-CSRF-Token':client.cookies['csrf_token'],'Origin':settings().frontend_url})).status_code==200
    async with Session() as db:
        assert (await db.scalar(select(User))).first_name=='Updated'
```

11. **Important blocks:** Arrange prepares real signed client via register_login; only smtp mocked. Act triggers the actual behavior described above. Assertions inspect database rows and HTTP outcomes, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm backend-tests pytest tests/test_api_contracts.py::test_rejected_csrf_does_not_mutate_profile -q
```

13. **Expected output:** Rejected writes return 403 without changes; trusted request updates the record.
14. **Actual execution result:** Passed. The API state checks and E2E-04 both ran.
15. **Debugging procedure:** Check cookie/header/Origin separately; HTTPX does not enforce SameSite, CORS or Secure like a browser.
16. **Limitations/related tests:** CORS governs browser cross-origin access; CSRF is unwanted authenticated action; XSS executes hostile code in the trusted origin. HTTPS enforcement remains configuration-dependent. See the source catalog and acceptance report for related coverage.

## Experiment 8: PostgreSQL constraints and schema versioning

1. **Experiment title:** PostgreSQL constraints and schema versioning.
2. **Learning objective:** Recognize DB guarantees independent of API validation.
3. **Engineering concept:** NOT NULL, foreign keys, uniqueness, rollback and migrations.
4. **Business requirement:** The database must reject invalid rows and preserve schema/data contracts.
5. **Potential failure:** An invalid FK or duplicate membership is accepted, or migration silently changes schema.
6. **Framework and reasoning:** Real PostgreSQL with SQLSTATE-specific assertions and Alembic.
7. **Application files/functions:** models; frozen 0001_foundation revision; alembic/env.py. Canonical example: [backend/tests/test_constraints.py](../backend/tests/test_constraints.py).
8. **Test case design:** Force real invalid inserts, inspect schema and compare model metadata; separate repeated-head sentinel test.
9. **Prerequisites/fixtures:** client fixture with guarded *_test DB, migrated baseline and fresh exception transactions.
10. **Complete test implementation:**

```python
"""DB-layer tests bypass HTTP validation to exercise PostgreSQL's last line of defence."""
import uuid
import pytest
from sqlalchemy import select,inspect
from sqlalchemy.exc import IntegrityError
from app.db.session import Session,engine
from app.db.models import User,Membership,MembershipRole,StudentEnrollment,Role

async def rejected(entity,code):
    # A fresh transaction is essential: PostgreSQL aborts a transaction after an
    # integrity error. Exiting begin() rolls it back before later assertions.
    with pytest.raises(IntegrityError) as captured:
        async with Session.begin() as db:
            db.add(entity)
            await db.flush()
    assert getattr(captured.value.orig,'sqlstate',None)==code

async def test_not_null_and_controlled_values(client):
    await rejected(User(first_name=None,last_name='Student',email='null@example.org'), '23502')
    await rejected(User(first_name='Test',last_name='Student',email='status@example.org',status='invented'), '23514')
    await rejected(User(first_name='Test',last_name='Student',email='UPPER@example.org'), '23514')
    async with Session() as db:
        assert not (await db.scalars(select(User))).all()

async def test_email_unique_constraint(client):
    async with Session.begin() as db:
        db.add(User(first_name='Test',last_name='Student',email='unique@example.org'))
    await rejected(User(first_name='Other',last_name='Student',email='unique@example.org'), '23505')
    async with Session() as db:
        assert len((await db.scalars(select(User))).all())==1

async def test_foreign_key_and_composite_constraints(client,tenants):
    await rejected(StudentEnrollment(membership_id=uuid.uuid4()), '23503')
    async with Session() as db:
        existing=await db.get(Membership,tenants['student'])
        user_id,institution_id=existing.user_id,existing.institution_id
        student=await db.scalar(select(Role).where(Role.name=='student'))
    await rejected(Membership(user_id=user_id,institution_id=institution_id), '23505')
    await rejected(MembershipRole(membership_id=existing.id,role_id=student.id), '23505')

async def test_schema_inventory_and_column_contract(client):
    expected={'users','roles','permissions','role_permissions','institutions','institution_memberships',
        'membership_roles','platform_user_roles','student_profiles','student_enrollments','auth_identities',
        'refresh_tokens','email_verification_tokens','password_reset_tokens','verification_requests','audit_logs'}
    # The original brief calls these 17 tables; there are actually 16 named business
    # tables in its list. Assert names, not a misleading historical numeric count.
    async with engine.connect() as db:
        def examine(connection):
            schema=inspect(connection)
            assert set(schema.get_table_names())==expected|{'alembic_version','categories','venues','events','event_categories','event_approval_requests',
                'event_organizers','event_schedules','event_eligibility','event_allowed_institutions','event_media','event_invitations'}
            columns={c['name']:c for c in schema.get_columns('users')}
            assert columns['first_name']['nullable'] is False
            assert columns['password_hash']['nullable'] is True
            assert columns['created_at']['type'].timezone is True
            assert set(schema.get_pk_constraint('membership_roles')['constrained_columns'])=={'membership_id','role_id'}
            assert any(i['name']=='uq_users_email_lower' and i['unique'] for i in schema.get_indexes('users'))
            foreign=schema.get_foreign_keys('student_enrollments')
            assert any(f['referred_table']=='institution_memberships' and f['constrained_columns']==['membership_id'] for f in foreign)
        await db.run_sync(examine)
```

11. **Important blocks:** Arrange prepares client fixture with guarded *_test db, migrated baseline and fresh exception transactions. Act triggers the actual behavior described above. Assertions inspect database rows and HTTP outcomes, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm backend-tests pytest tests/test_constraints.py tests/test_migrations.py -q
```

13. **Expected output:** Expected 23502/23503/23505/23514 errors; exact table set; upgrade/check preserve sentinel.
14. **Actual execution result:** Four constraint cases and two migration cases passed.
15. **Debugging procedure:** Check SQLSTATE instead of accepting arbitrary IntegrityError; use a new transaction after rollback.
16. **Limitations/related tests:** 16 business tables plus Alembic version table. Only one schema revision currently exists. See the source catalog and acceptance report for related coverage.

## Experiment 9: Real browser identity lifecycle

1. **Experiment title:** Real browser identity lifecycle.
2. **Learning objective:** See how browser contexts and real services integrate.
3. **Engineering concept:** End-to-end integration, recovery and identity/cache isolation.
4. **Business requirement:** Students recover access, revoke one session and switch users without leaking data.
5. **Potential failure:** Mocked components pass but cookies, SMTP or query cache integration fails.
6. **Framework and reasoning:** Playwright uses real Next/FastAPI/PostgreSQL/Mailpit and separate contexts.
7. **Application files/functions:** e2e/sessions.spec.ts and e2e/helpers.ts; security UI. Canonical example: [frontend/e2e/sessions.spec.ts](../frontend/e2e/sessions.spec.ts).
8. **Test case design:** Recovery; old/new credential checks; selective revocation; Alpha-to-Beta switch and cookie flags.
9. **Prerequisites/fixtures:** Isolated live stack and Mailpit; helper implementation included in appendix.
10. **Complete test implementation:**

```typescript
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
```

11. **Important blocks:** Arrange prepares isolated live stack and mailpit; helper implementation included in appendix. Act triggers the actual behavior described above. Assertions inspect the application-specific result, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm e2e npm run test:e2e -- sessions.spec.ts
```

13. **Expected output:** E2E-02/03/05 pass; no trace/screenshot reveals tokens; other context remains valid.
14. **Actual execution result:** Six Chromium journeys passed against the live isolated stack. See Experiment 15 for first-run failures.
15. **Debugging procedure:** Use UI mode from strategy; inspect safe request status and record IDs, not action links.
16. **Limitations/related tests:** Browser cookie tests over HTTP cannot establish production HTTPS deployment security. See the source catalog and acceptance report for related coverage.

## Experiment 10: Infrastructure, persistence and regression evidence

1. **Experiment title:** Infrastructure, persistence and regression evidence.
2. **Learning objective:** Separate container lifetime from database storage and demonstrate a useful test failure.
3. **Engineering concept:** Persistence, service readiness, supply chain and regression mutation.
4. **Business requirement:** Recreation must retain a fictional record and watchers must observe changes.
5. **Potential failure:** Container recreation loses records, service starts too early or coordination regression escapes tests.
6. **Framework and reasoning:** Compose/Python probes plus a disposable-copy Vitest negative control.
7. **Application files/functions:** run-acceptance.py; infrastructure_probe.py; check-hot-reload.py. Canonical example: [scripts/demonstrate-refresh-regression.py](../scripts/demonstrate-refresh-regression.py).
8. **Test case design:** Named test volume, sentinel before/after recreation; temporary watcher sources; remove refresh guard in a copy.
9. **Prerequisites/fixtures:** Docker for infra; installed frontend dependencies for negative control.
10. **Complete test implementation:**

```python
"""Negative control in a disposable source copy; the application is never edited."""
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'frontend/src/services/api.ts'
before=hashlib.sha256(source.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='campus-regression-',dir='/private/tmp' if Path('/private/tmp').exists() else None) as folder:
    temp=Path(folder).resolve()
    original=source.read_text()
    assert original.count('refreshing??=')==1
    (temp/'api.ts').write_text(original.replace('refreshing??=','refreshing='))
    shutil.copy(ROOT/'frontend/src/services/api.test.tsx',temp/'api.test.tsx')
    (temp/'node_modules').symlink_to(ROOT/'frontend/node_modules',target_is_directory=True)
    config=temp/'vitest.config.mjs'
    config.write_text('export default '+json.dumps({'root':str(temp),'test':{'environment':'jsdom','include':['*.test.tsx']}}))
    report=temp/'results.json'
    run=subprocess.run([str(ROOT/'frontend/node_modules/.bin/vitest'),'run','--config',str(config),'--reporter=json','--outputFile',str(report)],cwd=temp,capture_output=True,text=True)
    if not report.exists(): raise RuntimeError('Regression experiment could not execute')
    data=json.loads(report.read_text())
    failed=[case['fullName'] for file in data['testResults'] for case in file['assertionResults'] if case['status']=='failed']
    expected='coordinates concurrent expired requests into one refresh'
    if not (run.returncode!=0 and len(failed)==1 and expected in failed[0]):
        raise RuntimeError('Negative control did not isolate the expected failure: '+json.dumps({'exit_code':run.returncode,'failed':failed,'total':data.get('numTotalTests'),'runtime_output':run.stderr[-1200:],'messages':[f.get('message','')[-1600:] for f in data.get('testResults',[])]}))
    assert hashlib.sha256(source.read_bytes()).hexdigest()==before
    summary={'result':'passed negative control','mutant_failed':True,'expected_failed_test':expected,'production_source_unchanged':True}
    path=ROOT/'.artifacts/regression-demo.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(summary,indent=2))
    print('Negative control passed: removing refresh coordination breaks its regression test; production source unchanged.')
```

11. **Important blocks:** Arrange prepares docker for infra; installed frontend dependencies for negative control. Act triggers the actual behavior described above. Assertions inspect the application-specific result, so a response or collection-only success cannot substitute for the business invariant. The bounded waits/mocks shown are limited to the stated layer.
12. **Exact command:**

```sh
python3 scripts/demonstrate-refresh-regression.py
```

13. **Expected output:** Negative control reports that the targeted mutant fails while production source is unchanged.
14. **Actual execution result:** The earlier negative control passed. Both recreation probes, both watchers and runtime restoration passed in the December 15 run.
15. **Debugging procedure:** If zero tests collect, fix temporary root/module resolution; a collection failure is not a successful mutant detection.
16. **Limitations/related tests:** The copy experiment demonstrates regression sensitivity, not historical proof of test-driven development. Run full acceptance for infrastructure/audits. See the source catalog and acceptance report for related coverage.

## Shared complete fixtures and helper implementations

These are included once to keep lab examples readable and avoid duplicating infrastructure. Do not copy production credentials into them.

### backend/tests/conftest.py

```python
"""Unit collection needs no engine; only DB fixtures perform destructive work."""
import asyncio
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock
import pytest
import pytest_asyncio
from app.core.testing import require_test_database

TEST_URL = os.environ.get("TEST_DATABASE_URL")
if TEST_URL:
    require_test_database(TEST_URL)
# Ignore development DATABASE_URL, including during collection of mixed suites.
# The non-listening placeholder permits pure unit configuration, never DB cleanup.
os.environ.update(DATABASE_URL=TEST_URL or "postgresql+asyncpg://unit:unit@127.0.0.1:1/not_configured_test",
                  APP_ENV="test", JWT_SECRET="test-only-secret-with-more-than-32-characters",
                  GOOGLE_CLIENT_ID="", GOOGLE_CLIENT_SECRET="")

async def migration(target):
    require_test_database(TEST_URL or "")
    process=await asyncio.create_subprocess_exec(sys.executable,"-m","alembic",*target,
        cwd=Path(__file__).resolve().parents[1],env={**os.environ,"DATABASE_URL":TEST_URL})
    assert await process.wait()==0

@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def migrated_database():
    # One suite, one isolated database. No xdist/parallel pytest processes.
    require_test_database(TEST_URL or "")
    from app.db.session import engine
    from sqlalchemy import text
    if engine.url != __import__("sqlalchemy").engine.make_url(TEST_URL):
        raise RuntimeError("Application engine does not target TEST_DATABASE_URL")
    async with engine.connect() as db:
        actual = await db.scalar(text("SELECT current_database()"))
        assert actual == engine.url.database and actual.endswith("_test")
        await db.rollback()
    await engine.dispose()
    await migration(("downgrade","base"))
    await migration(("upgrade","head"))
    # Snapshot the actual migrated catalog once. Restore it between tests even
    # when a platform administrator has modified or removed a seed category.
    from app.db.models import Category
    from sqlalchemy import select
    async with engine.connect() as db:
        catalog = [dict(row) for row in (await db.execute(select(Category.__table__))).mappings()]
    await engine.dispose()
    yield catalog
    await engine.dispose()

async def clean_business_data(catalog):
    from app.db.base import Base
    from app.db.session import engine
    import app.db.models
    from sqlalchemy import text
    keep={"roles","permissions","role_permissions"}
    tables=[table.name for table in Base.metadata.sorted_tables if table.name not in keep]
    async with engine.begin() as db:
        await db.execute(text("TRUNCATE " + ",".join('"'+t+'"' for t in tables) + " CASCADE"))
        if catalog:
            await db.execute(app.db.models.Category.__table__.insert(),catalog)
    await engine.dispose()

@pytest.fixture
async def client(migrated_database,monkeypatch,request):
    from app.main import app, attempts
    from app.db.session import engine
    from httpx import AsyncClient, ASGITransport
    await clean_business_data(migrated_database)
    attempts.clear()
    smtp=AsyncMock()
    monkeypatch.setattr("app.modules.auth.service.aiosmtplib.send",smtp)
    app.state.test_smtp=smtp
    try:
        async with AsyncClient(transport=ASGITransport(app=app),base_url="http://test") as value:
            yield value
    finally:
        if request.node.get_closest_marker("migration"):
            await engine.dispose()
            await migration(("upgrade","head"))
        await clean_business_data(migrated_database)
        await engine.dispose()

def pytest_collection_modifyitems(items):
    """Exactly one primary layer makes ordered category runs non-overlapping."""
    for item in items:
        name=item.originalname or item.name
        if "/unit/" in str(item.path): category="unit"
        elif "migration" in name: category="migration"
        elif "test_storage.py" in str(item.path): category="storage"
        elif "test_configuration_api.py" in str(item.path): category="api"
        elif "constraints" in str(item.path): category="database"
        elif any(word in name for word in ("concurrent","serializes")): category="concurrency"
        elif any(file in str(item.path) for file in ("test_integration.py", "test_api_contracts.py", "test_event_api.py", "test_lifecycle_api.py")): category="api"
        else: category="security"
        item.add_marker(getattr(pytest.mark,category))
        item.user_properties.append(("case_id",item.nodeid))

@pytest.fixture
async def tenants(client):
    from tenant_fixtures import build_tenants
    return await build_tenants()
```

### backend/tests_support.py

```python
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
```

### backend/tenant_fixtures.py

```python
from sqlalchemy import select
from app.db.session import Session
from app.db.models import (User,Institution,Membership,Role,Permission,RolePermission,
    MembershipRole,PlatformUserRole,VerificationRequest,AuditLog)
from app.core.security import hasher,now
from tests_support import post

async def build_tenants():
    async with Session.begin() as db:
        roles={name:await db.scalar(select(Role).where(Role.name==name)) for name in ['student','organizer','faculty','institution_admin','platform_admin','volunteer']}
        # Test the migrated authorization matrix without manufacturing grants.
        schools=[Institution(name='School '+str(i),slug='school-'+str(i),institution_type='school',verification_status='approved') for i in range(2)]
        users={name:User(first_name='Fictional',last_name=name,email=name+'@example.org',password_hash=hasher.hash('tenancy-password-123'),email_verified_at=now()) for name in ['admin','student','platform','organizer','other_admin','other_student']}
        db.add_all([*schools,*users.values()]);await db.flush()
        db.add(PlatformUserRole(user_id=users['platform'].id,role_id=roles['platform_admin'].id))
        admin=Membership(user_id=users['admin'].id,institution_id=schools[0].id,status='active')
        student=Membership(user_id=users['student'].id,institution_id=schools[0].id,status='pending')
        cross=Membership(user_id=users['student'].id,institution_id=schools[1].id,status='pending')
        db.add_all([admin,student,cross]);await db.flush()
        db.add_all([MembershipRole(membership_id=admin.id,role_id=roles['institution_admin'].id),MembershipRole(membership_id=student.id,role_id=roles['student'].id)])
        for who,institution,role_name in [('organizer',0,'organizer'),('other_admin',1,'institution_admin'),('other_student',1,'student')]:
            row=Membership(user_id=users[who].id,institution_id=schools[institution].id,status='active')
            db.add(row);await db.flush()
            db.add(MembershipRole(membership_id=row.id,role_id=roles[role_name].id))
        return {'schools':[s.id for s in schools],'admin':admin.id,'student':student.id,'cross':cross.id}
```

### frontend/e2e/helpers.ts

```typescript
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
```

## Experiment 11: Component boundaries, loading and failure feedback

1. **Experiment title:** Component-level request lifecycle.
2. **Learning objective:** Exercise a real form while controlling only its external network/router boundaries.
3. **Engineering concept:** AAA, mocks, deterministic deferred promises, validation partitions and regression behavior.
4. **Business requirement:** Prevent duplicate registration/login submissions and present understandable feedback.
5. **Potential failure:** Slow requests permit duplicate submissions, invalid values reach the API, or failures navigate as success.
6. **Framework and reasoning:** Vitest/RTL is cheaper and more diagnostic than repeating every input case in a browser.
7. **Application files/functions:** AuthForm, React Query mutations and the centralized api boundary.
8. **Design:** Valid registration; slow login controlled by a promise; credential/server/network feedback; minimum/maximum password boundaries.
9. **Fixtures/prerequisites:** Installed frontend dependencies, JSDOM, a fresh QueryClient for each render, cleanup after each case.
10. **Complete implementation:**

```typescript
import React from 'react';
import {afterEach,beforeEach,it,expect,vi} from 'vitest';
import {cleanup,render,screen,fireEvent,waitFor} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {AuthForm} from './form';
const {push}=vi.hoisted(()=>({push:vi.fn()}));
vi.mock('next/navigation',()=>({useRouter:()=>({push})}));
vi.mock('@/services/api',()=>({api:vi.fn()}));
import {api} from '@/services/api';
afterEach(cleanup);
beforeEach(()=>{vi.mocked(api).mockReset();push.mockReset();});
function arrange(mode:'login'|'register'){
 // Real form, resolver, QueryClient and DOM; only the network boundary/router are mocked.
 render(<QueryClientProvider client={new QueryClient({defaultOptions:{mutations:{retry:false}}})}><AuthForm mode={mode}/></QueryClientProvider>);
 if(mode==='register'){
  fireEvent.change(screen.getByLabelText('first name'),{target:{value:'Fictional'}});
  fireEvent.change(screen.getByLabelText('last name'),{target:{value:'Student'}});
 }
 fireEvent.change(screen.getByLabelText('email'),{target:{value:'student@example.org'}});
 fireEvent.change(screen.getByLabelText('password'),{target:{value:'laboratory-password-123'}});
}
it('submits valid registration data and displays the generic success',async()=>{
 vi.mocked(api).mockResolvedValue({message:'Check your email'});
 arrange('register');
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 await screen.findByText('Check your email');
 expect(api).toHaveBeenCalledWith('/auth/register','POST',{first_name:'Fictional',last_name:'Student',email:'student@example.org',password:'laboratory-password-123'});
 expect(push).not.toHaveBeenCalled();
});
it('disables submission while the same request is pending',async()=>{
 // A controlled promise reproduces slow network behavior without arbitrary sleeps.
 let finish!:(value:Record<string,unknown>)=>void;
 vi.mocked(api).mockImplementation(()=>new Promise(resolve=>{finish=resolve;}) as ReturnType<typeof api>);
 arrange('login');
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 const pending=await screen.findByRole('button',{name:'Please wait…'});
 expect((pending as HTMLButtonElement).disabled).toBe(true);
 fireEvent.click(pending);
 expect(api).toHaveBeenCalledTimes(1);
 finish({message:'Signed in'});
 await waitFor(()=>expect(push).toHaveBeenCalledWith('/onboarding'));
});
it.each(['Invalid email or password','Check the submitted fields','Network unavailable'])('renders failure feedback: %s',async(message)=>{
 vi.mocked(api).mockRejectedValue(new Error(message));
 arrange('login');
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 expect((await screen.findByRole('alert')).textContent).toContain(message);
 expect(push).not.toHaveBeenCalled();
});
it.each([11,129])('rejects a registration password of length %s',async(length)=>{
 arrange('register');
 fireEvent.change(screen.getByLabelText('password'),{target:{value:'a'.repeat(length-1)+'1'}});
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 await screen.findByRole('alert');
 expect(api).not.toHaveBeenCalled();
});
it.each([12,128])('accepts a registration password at the %s-character boundary',async(length)=>{
 vi.mocked(api).mockResolvedValue({message:'Check your email'});
 arrange('register');
 const value='a'.repeat(length-1)+'1';
 fireEvent.change(screen.getByLabelText('password'),{target:{value}});
 fireEvent.click(screen.getByRole('button',{name:'Continue'}));
 await screen.findByText('Check your email');
 expect(api).toHaveBeenCalledWith('/auth/register','POST',expect.objectContaining({password:value}));
});

```

11. **Important blocks:** arrange() renders the actual resolver/form. api is mocked, so no backend authorization claim is made. A deliberately unresolved promise keeps the UI pending until the test resolves it, avoiding a timing sleep. Assertions check request count/payload, disabled button, feedback and navigation. cleanup prevents one rendered form from contaminating the next case.
12. **Exact command:**

```sh
npm --prefix frontend test -- src/features/auth/workflows.test.tsx
```

13. **Expected output:** The file's nine cases pass; failures identify an observable form or navigation regression.
14. **Actual execution result:** This file's nine cases passed as part of 26 tests on Vitest 4.1.12.
15. **Debugging:** Identify whether schema validation prevented mutation, mutation remained pending, or the callback failed. Do not replace the component with a fake form or increase sleeps.
16. **Limitations/related tests:** API/database tests prove authentication and persisted state; Playwright proves real cookies/SMTP. See api.test.tsx and E2E-01/02 for those boundaries.

## Complete infrastructure implementations referenced by Experiment 10

The entrypoint and probes below operate only on the fixed isolated Compose project. They are authored but have not run past Docker preflight in this session.

### scripts/run-acceptance.py

```python
"""Ordered acceptance orchestration with explicit, sanitized evidence and exit codes."""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.artifacts'
OUT.mkdir(exist_ok=True)
COMPOSE=['docker','compose','-p','campus-acceptance','-f',str(ROOT/'compose.test.yaml')]
RESULTS=[]

def redact(value):
    value=re.sub(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+','[REDACTED JWT]',value)
    value=re.sub(r'(?i)((?:password|secret|token|authorization)[\w-]*[\s:=]+)[^\s,;]+',r'\1[REDACTED]',value)
    return re.sub(r'[A-Za-z0-9_-]{60,}','[REDACTED OPAQUE VALUE]',value)

def stage(name,args):
    try:
        result=subprocess.run(args,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=1800)
        code,output=result.returncode,result.stdout
    except OSError as error:
        code,output=127,str(error)
    except subprocess.TimeoutExpired:
        code,output=124,"Stage exceeded the 1800-second deadline"
    safe=redact(output)
    (OUT/(name+'.log')).write_text(safe)
    print(safe,end='',flush=True)
    status='passed' if code==0 else 'failed'
    if code and any(reason in output for reason in ('permission denied','ENOTFOUND','No module named','No such file')):
        status='blocked'
    RESULTS.append({'stage':name,'status':status,'exit_code':code,'evidence':name+'.log'})
    for report in OUT.glob('*.xml'):
        report.write_text(redact(report.read_text()))
    (OUT/'summary.json').write_text(json.dumps(RESULTS,indent=2))
    return code==0

parser=argparse.ArgumentParser()
parser.add_argument('--category',choices=['unit','migration','database','api','security','concurrency','storage'])
parser.add_argument('--keep',action='store_true',help='Keep only the isolated test services after debugging')
args=parser.parse_args()

def backend(category):
    command=COMPOSE+['run','--build','--rm','--user','0']
    if category=='unit': command+=['--no-deps']
    command+=['backend-tests','pytest','-q','tests/unit' if category=='unit' else 'tests','-m',category,
        '--cov=app','--cov-append','--cov-report=term-missing','--cov-report=json:/artifacts/backend-coverage.json',
        '--junitxml=/artifacts/backend-'+category+'.xml','--tb=short','--assert=plain','--show-capture=no']
    return stage('backend-'+category,command)

if not stage('docker-preflight',['docker','info','--format','{{.ServerVersion}}']):
    RESULTS[-1]['status']='blocked'
    (OUT/'summary.json').write_text(json.dumps(RESULTS,indent=2))
    sys.exit(1)

try:
    if not stage('compose-config',COMPOSE+['config','--quiet']): sys.exit(1)
    if args.category:
        sys.exit(0 if backend(args.category) else 1)
    # Start fresh, but remove only this fixed project's labeled test volume.
    if not stage('clean-test-project',COMPOSE+['down','--remove-orphans']): sys.exit(1)
    for volume in ('campus-acceptance_postgres_test_data','campus-acceptance_media_test_data'):
        inspect=subprocess.run(['docker','volume','inspect',volume],capture_output=True,text=True)
        if inspect.returncode==0:
            labels=json.loads(inspect.stdout)[0].get('Labels') or {}
            if labels.get('com.docker.compose.project')!='campus-acceptance':
                raise RuntimeError('Refusing to remove a volume without the isolated project label')
            if not stage('clean-test-volume' if 'postgres' in volume else 'clean-media-volume',['docker','volume','rm',volume]): sys.exit(1)
    # Reset accumulated coverage, not application data.
    for file in OUT.glob('.coverage*'): file.unlink()
    backend('unit')
    stage('frontend-unit',COMPOSE+['run','--build','--rm','--no-deps','frontend-tests'])
    for category in ['migration','database','api','security','concurrency','storage']:
        backend(category)
    started=stage('live-stack',COMPOSE+['up','--build','-d','--wait','backend','frontend'])
    if started:
        stage('browser',COMPOSE+['run','--build','--rm','e2e'])
        probe=COMPOSE+['exec','-T','--user','0','backend','python','-m','scripts.infrastructure_probe']
        stage('network-readiness',probe+['services','/artifacts/sentinel.json'])
        if stage('sentinel-create',probe+['create','/artifacts/sentinel.json']):
            if stage('backend-recreation',COMPOSE+['up','-d','--no-deps','--force-recreate','--wait','backend']):
                stage('backend-persistence',probe+['assert','/artifacts/sentinel.json'])
            if stage('postgres-recreation',COMPOSE+['up','-d','--no-deps','--force-recreate','--wait','postgres']):
                stage('postgres-persistence',probe+['assert','/artifacts/sentinel.json'])
        stage('hot-reload',[sys.executable,str(ROOT/'scripts/check-hot-reload.py')])
    stage('npm-audit',COMPOSE+['run','--rm','--no-deps','frontend-tests','npm','audit','--json'])
    stage('npm-production-audit',COMPOSE+['run','--rm','--no-deps','frontend-tests','npm','audit','--omit=dev','--json'])
    stage('python-audit',COMPOSE+['run','--rm','--no-deps','backend-tests','pip-audit','--format','json'])
    # The second Vitest and Playwright passes reuse their JUnit locations.
    # Keep distinct first-pass evidence even if a later regression fails.
    for suite in ("frontend", "browser"):
        if any(r["stage"] == ("frontend-unit" if suite == "frontend" else "browser")
               and r["status"] == "passed" for r in RESULTS):
            report = OUT / (suite + ".xml")
            (OUT / (suite + "-first.xml")).write_bytes(report.read_bytes())
    # Independent regression results are retained even after earlier failures.
    stage('frontend-regression',COMPOSE+['run','--rm','--no-deps','frontend-tests'])
    stage('backend-regression',COMPOSE+['run','--rm','--user','0','backend-tests','pytest','-q','--tb=short','--assert=plain','--show-capture=no','--junitxml=/artifacts/backend-regression.xml'])
    if started: stage('browser-regression',COMPOSE+['run','--rm','e2e'])
    if started and all(r["status"] == "passed" for r in RESULTS):
        stage("inventory", [sys.executable, str(ROOT/"scripts/compare-inventory.py")])
finally:
    if not args.keep:
        stage('test-cleanup',COMPOSE+['down','--remove-orphans'])
        # Named volume intentionally survives a debugging run; next full run validates
        # its label and removes ONLY this test volume before the fresh-start check.
# Do not collapse blocked, failed or unexecuted tests into a successful suite.
sys.exit(0 if RESULTS and all(r['status']=='passed' for r in RESULTS) else 1)
```

### backend/scripts/infrastructure_probe.py

```python
"""Test-only persistence sentinel and real service probes; never use development DB."""
import asyncio
import json
import socket
import sys
import uuid
from pathlib import Path
from urllib.request import urlopen
from app.core.config import settings
from app.core.testing import require_test_database
from app.db.session import Session,engine
from app.db.models import User
from sqlalchemy import text

async def main(action,path):
    config=settings()
    if config.app_env!='test': raise RuntimeError('Test environment required')
    require_test_database(config.database_url)
    async with engine.connect() as db:
        actual = await db.scalar(text('SELECT current_database()'))
        if actual != engine.url.database or not actual.endswith('_test'):
            raise RuntimeError('Unsafe actual database')
        if action == 'services':
            from alembic.config import Config
            from alembic.script import ScriptDirectory
            head = ScriptDirectory.from_config(Config('alembic.ini')).get_current_head()
            assert head and await db.scalar(text('SELECT version_num FROM alembic_version')) == head
            print('Connected to', actual, 'at Alembic head', head)
    if action in ('create','assert'):
        from app.db.models import Media
        from app.modules.events.media import store
        from sqlalchemy import select
        from hashlib import sha256
        async with Session() as db:
            uploads=list(await db.scalars(select(Media)))
            assert {'poster','brochure'} <= {m.media_type for m in uploads}
            for item in uploads:
                data=store.read(item.storage_key,item.checksum)
                assert len(data)==item.size_bytes
                assert sha256(data).hexdigest()==item.checksum
                # Also exercise the same-origin proxy with a real published object.
                url=f'http://frontend:3000/api/v1/public/events/{item.event_id}/media/{item.id}'
                with urlopen(url,timeout=10) as response:
                    assert response.status==200 and response.read()==data
            print('Verified uploaded files on disk and over HTTP:',len(uploads))
    file=Path(path)
    if action=='create':
        id=uuid.uuid4()
        expected={'id':str(id),'first_name':'Persistence','last_name':'Sentinel','email':f'persistence-{id}@example.org','status':'active'}
        async with Session.begin() as db:
            db.add(User(**{**expected,'id':id}))
        file.write_text(json.dumps(expected))
    elif action=='assert':
        expected=json.loads(file.read_text())
        async with Session() as db:
            user=await db.get(User,uuid.UUID(expected['id']))
            assert user is not None
            actual={key:str(getattr(user,key)) for key in expected}
            assert actual==expected, 'Persistence sentinel changed'
    elif action=='services':
        for host in ('postgres','backend','frontend','mailpit'):
            assert socket.getaddrinfo(host,None), 'Internal DNS failed'
        for url in ('http://backend:8000/health','http://backend:8000/ready','http://frontend:3000/login','http://frontend:3000/api/v1/institutions','http://mailpit:8025/api/v1/messages'):
            with urlopen(url,timeout=10) as response:
                assert response.status==200
    else: raise ValueError('Unknown probe')
    await engine.dispose()
    print('Infrastructure probe passed:',action)
if __name__=='__main__': asyncio.run(main(sys.argv[1],sys.argv[2]))
```

### scripts/check-hot-reload.py

```python
"""Exercise watchers on disposable source copies, never on the working tree."""
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=['docker','compose','-p','campus-acceptance','-f',str(ROOT/'compose.test.yaml')]

def run(args): subprocess.run(args,cwd=ROOT,check=True)

def wait_for(url,marker):
    # Poll a real observable condition with a deadline; not a fixed startup sleep.
    code='import urllib.request; print(urllib.request.urlopen('+repr(url)+',timeout=3).read().decode())'
    deadline=time.monotonic()+45
    while time.monotonic()<deadline:
        result=subprocess.run(BASE+['exec','-T','backend','python','-c',code],capture_output=True,text=True)
        if result.returncode==0 and marker in result.stdout: return
        time.sleep(.5)
    raise RuntimeError('Hot reload condition not observed before deadline')

with tempfile.TemporaryDirectory(prefix='campus-hot-reload-',dir=ROOT/'.artifacts') as folder:
    temporary=Path(folder)
    shutil.copytree(ROOT/'backend/app',temporary/'app',ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(ROOT/'frontend/src',temporary/'src')
    override=temporary/'override.json'
    override.write_text(json.dumps({'services':{
        'backend':{'command':['uvicorn','app.main:app','--host','0.0.0.0','--port','8000','--reload','--no-access-log'],'volumes':[str(temporary/'app')+':/app/app']},
        'frontend':{'image':'campus-acceptance-frontend-watch:local','build':{'context':str(ROOT/'frontend'),'target':'build'},'command':['npm','run','dev','--','--hostname','0.0.0.0','--webpack'],'volumes':[str(temporary/'src')+':/app/src']}
    }}))
    try:
        run(BASE+['-f',str(override),'up','--build','-d','backend','frontend'])
        wait_for('http://backend:8000/health','ok')
        wait_for('http://frontend:3000/','Your campus account')
        main=temporary/'app/main.py'
        text=main.read_text()
        assert 'return {"status":"ok"}' in text
        main.write_text(text.replace('return {"status":"ok"}','return {"status":"reload-observed"}'))
        page=temporary/'src/app/page.tsx'
        text=page.read_text()
        assert 'Your campus account' in text
        page.write_text(text.replace('Your campus account','Reload observed campus account'))
        wait_for('http://backend:8000/health','reload-observed')
        wait_for('http://frontend:3000/','Reload observed campus account')
        print('Both development watchers observed temporary source changes')
    finally:
        # Restore isolated runtime services before removing the mounted copies.
        run(BASE+['up','-d','--force-recreate','--wait','backend','frontend'])
```

## Experiment 12 — Passwordless accounts and timing padding

### A nullable database column reaches a string API

The original unit run passed 40 cases and failed `test_malformed_password_hash_fails_closed[None]`. A missing password should produce `False`. Instead Argon2 tried to encode `None` as ASCII and raised `AttributeError`. The nullable Text column in [User](../backend/app/modules/users/models.py) is intentional. An external identity can exist without a local password. The change-password route passes the column directly to [verify](../backend/app/core/security.py).

Before the fix, the verifier relied on the parser to reject every bad input.

```python
try: return hasher.verify(hashed, password)
except (VerificationError, InvalidHashError, TypeError): return False
```

After the fix, the verifier checks that there is an ASCII encoding to parse. It leaves format validation and the actual comparison to Argon2.

```python
if not hashed or not hashed.isascii():
    return False
try: return hasher.verify(hashed, password)
except (VerificationError, InvalidHashError): return False
```

Catching every AttributeError could conceal a programming mistake inside the library. The [unit cases](../backend/tests/unit/test_crypto_policy.py) cover valid salted Argon2id hashes, wrong passwords, NULL, empty, truncated, non-ASCII and plaintext storage. The plaintext case deliberately matches the submitted value. Run `./scripts/test-acceptance.sh --category unit`. All 44 cases passed after correcting an editing error that applied a hash prefix assertion to an opaque random token.

### A timing comparison cannot establish identity

Reviewing [login](../backend/app/modules/auth/router.py) revealed a separate authorization bug. Unlike change-password, login already substituted a dummy hash. Previously it used a fixed input and accepted a successful comparison for any active user.

```python
valid = await run_in_threadpool(verify, body.password, user.password_hash if user and user.password_hash else DUMMY)
if not valid or not user or user.status != "active":
    raise HTTPException(401, "Invalid email or password")
```

An active OAuth-only account could therefore reach [issue](../backend/app/modules/auth/service.py) on a dummy match. The new code computes a random dummy hash once at startup and checks the actual credential separately.

```python
DUMMY = hasher.hash(secrets.token_urlsafe(32))
# Inside login, after locking the user row
stored = user.password_hash if user else None
valid = await run_in_threadpool(verify, body.password, stored or DUMMY)
if not stored or not valid or not user or user.status != "active":
    raise HTTPException(401, "Invalid email or password")
```

Both absent users and passwordless users still incur a real Argon2 comparison in a worker thread. This avoids a cheap early exit without claiming identical wall-clock timing. No provider callback or linking rule changed.

In [test_oauth_only_rejects_password_login](../backend/tests/test_api_contracts.py), commit an active verified user and Google identity to PostgreSQL. Set only the dummy hash to a known match or mismatch. Send real ASGI login requests for missing and existing identities. Expect the same generic 401, no cookies, no refresh row, unchanged login time, NULL hash and intact identity. This test isolates password login from the external provider. Run `./scripts/test-acceptance.sh --category api`.

## Experiment 13 — Test the session lifetime on the wire

**Application contract bug.** In the first API run, 15 of 16 tests passed. [test_cookie_lifetime_and_scope](../backend/tests/test_api_contracts.py) failed on the missing `expires=` attribute. The original [issue](../backend/app/modules/auth/service.py) set relative lifetimes only. Max-Age already limited browser lifetime. The additional requirement for an absolute date came from the repository test.

| Cookie | Before | After |
|---|---|---|
| Access | `max_age=settings().jwt_access_token_expire_minutes*60` | `max_age=access_seconds, expires=access_seconds` |
| Refresh and CSRF | `max_age=settings().jwt_refresh_token_expire_days*86400` | `max_age=refresh_seconds, expires=refresh_seconds` |

The cookie encoder converts the integer expiry offset to an HTTP date. One duration drives both attributes on each cookie. The regression parses the date and bounds it by the request start and finish plus the configured lifetime, allowing for second precision. Keep checking all three headers, host scope, SameSite, path and production security flags. The server still checks JWT expiry and persisted revocation independently.

## Experiment 14 — Keep database I/O explicit during serialization

**Application bug.** In the first security run, 40 of 42 cases passed. Both [test_institution_verification_and_privileged_role_scope and test_institution_verification_rejection](../backend/tests/test_tenancy.py) expected HTTP 200 from an authorized decision. Both raised `MissingGreenlet` in [serialize](../backend/app/modules/institutions/router.py). An exception here rolls back the enclosing transaction.

Follow [decide](../backend/app/modules/administration/router.py) from the locked request to the institution lookup. Changing the status and then querying can trigger autoflush. The SQL expression `onupdate=func.now()` on [Entity.updated_at](../backend/app/db/mixins.py) leaves an expired attribute. Reading it in a synchronous dictionary comprehension attempts implicit database I/O. Disabling expiration on commit does not address this earlier flush.

Previously, the function ended immediately after adding the audit entry.

```python
return serialize(row)
```

The new ending explicitly fetches the generated value inside the same transaction.

```python
await db.flush()
await db.refresh(row, attribute_names=["updated_at"])
return serialize(row)
```

Reproduce with `./scripts/test-acceptance.sh --category security`. Each direction now compares the returned status and timestamp with a fresh database session. Retain denial, duplicate review, scoped admin grant and rejection-without-membership checks. This distinguishes a correctly committed decision from a response that merely looks successful.

## Experiment 15 — Diagnose test infrastructure separately

**Browser fixture problems.** On the first real Chromium pass, E2E-03 and E2E-05 passed. E2E-02, 04 and 06 matched two alerts, including Next.js's route announcer. The masked screenshots and network traces under `.artifacts/failures` complement the strict-mode errors in `.artifacts/first-full/browser.log`. The API returned the expected 401 or 403. Scope `page.getByRole('alert')` to `page.getByRole('main').getByRole('alert')` and keep the exact error checks. E2E-01 never found the two options via `getByLabel('Institution',{exact:true})` on the wrapping label. Use `getByRole('combobox',{name:'Institution',exact:true})` and still require two options and a real approval. See [auth.spec.ts](../frontend/e2e/auth.spec.ts) and [sessions.spec.ts](../frontend/e2e/sessions.spec.ts).

**Environment configuration.** In [check-hot-reload.py](../scripts/check-hot-reload.py), both source markers appeared but restoration exited with code 1. The frontend container exited with code 0 before becoming healthy. The override built the development target under the runtime tag, so restoring the service started the wrong default command. The initial browser regression was consequently unexecuted. Change the override from `{'build': {...}}` to `{'image': 'campus-acceptance-frontend-watch:local', 'build': {...}}`. Verify both markers, restoration and a second browser pass against the runtime.

**Dependency configuration.** The initial image audit reported 12 entries, six distinct advisory IDs, for the base image's pip 25.0.1. In [backend/Dockerfile](../backend/Dockerfile), install `pip==26.3.1` before installing project dependencies. Compare both audit logs and verify the installed version. A registry cannot audit the unpublished local project itself. Its behavior is covered by the application tests.


### Rerun evidence for Experiments 12–15

On December 15 the isolated run passed 44 unit, 2 migration, 4 database, 16 API, 42 security and 9 concurrency tests. Both OAuth-only login variants and the cookie lifetime check passed in the API group. Approval and rejection passed in the security group. All six Chromium scenarios executed and passed, including the four that originally failed. See [the acceptance report](acceptance-report.md) for infrastructure, audits and the separate regression pass.

## Phase 2A practice · Drafts and tenant boundaries

Start with the [engineering walkthrough](phase-2-engineering-walkthrough.md). Each command uses the isolated project. Run them sequentially. The earlier experiments describe the Phase 1 run. The shared fixtures and schema example track the current migration head.

### Exercise 16 · Predict which layer rejects the write

Read [test_invalid_event](../backend/tests/unit/test_event_policy.py) and [test_event_constraints](../backend/tests/test_event_constraints.py). Predict the outcome for an end equal to start, team mode missing one bound, two identical category IDs and a valid venue in the wrong school. Run `./scripts/test-acceptance.sh --category unit` and then `./scripts/test-acceptance.sh --category database`. Explain why a valid UUID can still yield 23503 and why comparing a NULL team bound with a number is insufficient. Look at the rejected helper's fresh transaction after each failing write.

### Exercise 17 · Upgrade with a real prior record

Run `./scripts/test-acceptance.sh --category migration`. Trace test_event_migration_preserves_phase_one from revision 0001 through 0002 and back. Locate the same UUIDs on both sides. Check the reexecuted seed's category names and the role-permission pairs. Predict which check would detect an organizer being granted approval. Verify that the final upgrade leaves metadata at head.

### Exercise 18 · Compare ownership with authority

Run `./scripts/test-acceptance.sh --category security` and then `./scripts/test-acceptance.sh --category api`. Follow test_creator_loses_access_on_revocation, test_non_owner_cannot_see_or_change_drafts and test_draft_crud_and_filters. Compare a revoked creator, another organizer, a foreign administrator and the host manager. Check the post-request audit and junction rows, including after rejected replacements. A draft configured for later public visibility must remain hidden.

### Exercise 19 · Two writers, one version

Run `./scripts/test-acceptance.sh --category concurrency`. In [test_concurrent_event_updates](../backend/tests/test_event_security.py), locate the barrier and the two HTTP clients. Trace the second request through managed_event and locked_draft. Explain why the persisted version must be 2, why either title can win and why exactly one update audit proves stronger evidence than a 409 alone.

The full run passed 67 unit, 3 migration, 6 database, 20 API, 47 security and 10 concurrency cases. These are combined Phase 1 and 2A counts. See the [separate milestone totals](acceptance-report.md).

## Phase 2B practice · Trust a specific review

Use the [walkthrough](phase-2-engineering-walkthrough.md) for the implementation and the [acceptance report](acceptance-report.md) for exact final results. Start at the repository root. Run the categories sequentially. Never point a test at a development database.

### Exercise 20 · Reject a stale decision

Run `./scripts/test-acceptance.sh --category unit`. In [test_review_bound_to_content_and_version](../backend/tests/unit/test_lifecycle_policy.py), keep the digest fixed and change the version. Then keep the version fixed and change the digest. Either change must invalidate publication. In test_scoped_actions, compare an independent reviewer with the person who submitted the debate. Trace both inputs through allowed_actions. A graph edge alone does not authorize a caller.

Run `./scripts/test-acceptance.sh --category security`. In [test_approval_cycle](../backend/tests/test_lifecycle.py), identify why the second reviewer receives 409 with version 2 and succeeds with version 6. Read the descending attempt list after resubmission. The rejected attempt must retain its original feedback. Compare the number of successful mutations with the nine audit records. A failed attempt must never increment the version.

### Exercise 21 · Break one part of the transaction

Run `./scripts/test-acceptance.sh --category migration` for test_approval_migration_retains_draft. The test inserts a draft and category link on 0002 and checks the same identities after upgrading. The earlier migration tests verify metadata and the complete downgrade path. Inspect the live probe separately for the active head.

Run `./scripts/test-acceptance.sh --category security` for test_failed_audit_rolls_back_review_and_event and test_duplicate_pending_guard. In the first case a deliberately invalid audit entry triggers a real PostgreSQL constraint. Expect HTTP 409, then read from another session. The event remains pending at version 2, the request has no reviewer and exactly two earlier audit rows exist. Remove the injected error and verify a normal approval succeeds. In the second case a new version bypasses the ordinary pair key but the pending-only index must return SQLSTATE 23505. Check the origin of the integrity error before changing the schema.

### Exercise 22 · Race an approval against rejection

Run `./scripts/test-acceptance.sh --category concurrency`. The seven [test_concurrent_lifecycle](../backend/tests/test_lifecycle.py) variants align requests immediately before their row lookup. Each uses an independent HTTP client and database session. Predict which final states are legal for each pair. Expect one 200, one 409, exactly one attempt, a single version increment and one more audit. With publish versus revise either winner is possible. With edit versus approve the edit cannot modify a pending event. Investigate a hang by checking barrier entry and the order of event and approval locks. Do not substitute a fixed sleep.

### Exercise 23 · Audit a public response

Run `./scripts/test-acceptance.sh --category api` for the private parent and completion cases, then `./scripts/test-acceptance.sh --category security` for audience, projection and production-gate checks. Locate the positive public listing before checking a denied detail. Compare the public result with the organizer workspace. The venue name can appear, while the private address, reviewer remarks, creator ID and audit data cannot. A pending or private ancestor cannot be used as a discovery shortcut. In production the entire discovery query stays closed.

### Exercise 24 · Preserve a person's edits

Run `npm --prefix frontend test -- src/features/events src/features/auth/login-cache.test.tsx`. In [events.test.tsx](../frontend/src/features/events/events.test.tsx), re-render the editor with version 4 after typing against version 3. Inspect the outgoing payload. It must carry version 3. The server conflict must keep the entered title and avoid navigation. Test the timezone round trip with `TZ=Asia/Kolkata npm --prefix frontend test -- src/features/events`. Check the local browser timezone if dates disagree.

For review controls, leave the rejection reason blank and verify no request. Hold the response pending, click the alternative action and verify a single request. Resolve with a 409 and inspect the reload message. Compare the query cache after refreshEvents and after a new login. The former invalidates event resources, while the latter removes the previous person's cache.

### Exercise 25 · Verify four identities in Chromium

Run `./scripts/test-acceptance.sh` for the complete suite. For a focused rerun with no competing acceptance process, use the following commands.

```sh
docker compose -p campus-acceptance -f compose.test.yaml up --build -d --wait backend frontend
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm e2e npm run test:e2e -- events.spec.ts
docker compose -p campus-acceptance -f compose.test.yaml down --remove-orphans
```

Trace [EVENT-01 through EVENT-06](../frontend/e2e/events.spec.ts). A producer writes, a reviewer decides, a visitor reads and an administrator from another institution attempts access. Independent contexts prevent accidental cookie sharing. EVENT-04 checks both attempts after correction. EVENT-06 checks the previously valid detail and waits for the list response after cancellation before asserting absence. A route returning an error could otherwise look like a successful empty list. Inspect `.artifacts/browser.log` and masked failure diagnostics. Never print cookies or store browser authentication state on disk.

### Phase 2B results on December 16, 2026

The isolated run passed 77 unit, 4 migration, 6 database, 23 API, 58 security and 17 concurrency cases. All 34 Vitest cases passed. A separate run with `TZ=Asia/Kolkata` passed the eight event component cases and the login cache check. Both Chromium runs passed EVENT-01 through EVENT-06 alongside all six earlier journeys. See the [acceptance report](acceptance-report.md) for the case inventory and evidence locations.

## Phase 2C practice

Start in the repository root with Docker running. Run **one command at a time**. Each category refreshes its own reports. Run the full suite last to obtain comparable evidence. Never substitute development Compose files or a development database URL. The [walkthrough](phase-2-engineering-walkthrough.md) explains the functions referenced here.

### Experiment 26 · Predict the shape of a migrated database

```sh
./scripts/test-acceptance.sh --category migration
./scripts/test-acceptance.sh --category database
```

Start with [test_configuration_migration_retains_review](../backend/tests/test_migrations.py). Write down the event, owner, institution, request identity and digest in the snapshot tuple. Compare the tuple before and after upgrading from 0003. The database inspector counts 22 relations including Alembic at 0003 and 28 at 0006. Look at test_schema_inventory_and_column_contract. Why use set equality as well as the count? Replacing a missing table with an unrelated table preserves a count. Compare the six added names individually. If a migration fails, inspect the first SQLSTATE and verify the database name in the test fixture before considering schema changes. A permission error creating btree_gist needs installation privileges on the isolated database.

### Experiment 27 · Reserve a room twice

```sh
./scripts/test-acceptance.sh --category concurrency
```

Trace test_concurrent_allocation in [test_configuration.py](../backend/tests/test_configuration.py). The first request starts at minute 0 and lasts 20 minutes. Predict the persisted row count for another start at minute 10, minute 20 and minute 10 at a different room. Expected counts are 1, 2 and 2. Both requests run in independent sessions. Inspect the committed count after both have returned. The [constraint test](../backend/tests/test_configuration_constraints.py) bypasses HTTP and isolates SQLSTATE 23P01. A timeout instead of 23P01 suggests lock contention. Check the event-before-venue lock order and the 10-second test lock timeout.

Repeat the reasoning for test_concurrent_hierarchy_cycle. Two transactions try to make each event the parent of the other. One edge survives. Contrast that case with test_concurrent_child_edit_during_parent_review where two independent writes both succeed. A child draft remains a draft.

### Experiment 28 · Revoke a capability and challenge a review

```sh
./scripts/test-acceptance.sh --category security
./scripts/test-acceptance.sh --category api
```

Use test_delegation and test_membership_revocation_removes_specialist as paired experiments. Revoke the assignment in one case and only the membership in the other. Confirm that a valid session cookie does not preserve authority. A useful negative test proves a positive operation first, repeats it after revocation, then reads PostgreSQL to ensure nothing was written.

Next read test_stale_agenda_digest in [test_access_rules.py](../backend/tests/test_access_rules.py). The test mutates a reviewed session with no version bump to isolate digest validation. Find the comparison in lifecycle.transition. Explain why the database must still say approved after the denied attempt. Trace test_public_agenda to verify that authorized reviewers can inspect session content while a public response contains no private meeting URL.

### Experiment 29 · Decide eligibility without registering anyone

```sh
./scripts/test-acceptance.sh --category unit
```

Use [test_participation.py](../backend/tests/unit/test_participation.py). Predict age on February 28 and March 1 for a leap-day birth. Evaluate the same grade and course on two different enrollments, then on the same enrollment. Identify why insufficient_information differs from ineligible. In the API exercise, test_student_eligibility_projection returns eligible with no student attributes. test_eligibility_inheritance combines an unresolved age and a closed ancestor allowlist. A known denial wins. Never infer consent or a reserved seat from this evaluator.

### Experiment 30 · Lose a file at each boundary

```sh
./scripts/test-acceptance.sh --category storage
```

Read [test_storage.py](../backend/tests/test_storage.py) and [test_files.py](../backend/tests/unit/test_files.py). Work through these checkpoints.

| Fault | Expected observation | Next diagnostic |
|---|---|---|
| Too many streamed bytes or invalid content | 422 with no metadata or object | Compare body cap, file cap, detected format and selected kind |
| Replacement save fails | 503 and original still retrievable | Compare original checksum with the served bytes |
| Check constraint fails after save | 409, unchanged draft version and no staged object | Inspect session.info cleanup branch and transaction rollback |
| Physical deletion fails | Metadata disappears and private retrieval returns 404 | Inventory the unreferenced key |
| Committed bytes missing or corrupt | 503 with no partial response | Restore the matching verified object from backup |

For a read-only inventory on an already running isolated stack, use the following command.

```sh
docker compose -p campus-acceptance -f compose.test.yaml exec -T backend python -m scripts.reconcile_media
```

Recovery requires an offline maintenance window. Stop all writers and verify backups and mount identity. Compare the report against database metadata before considering the explicit --offline-cleanup option. The command locks metadata against writers, considers only server-shaped keys older than 24 hours and never deletes referenced objects. Recheck the report afterward. A missing referenced file requires restoration, not orphan cleanup. The suite exercises compensation with temporary directories. It does not certify production backup recovery.

### Experiment 31 · Use independent browser identities

```sh
npm --prefix frontend test -- src/features/events/configure.test.tsx
./scripts/test-acceptance.sh
```

Trace [CONFIG-01 through CONFIG-07](../frontend/e2e/events.spec.ts). Session reuse stays in memory and every actor has a separate browser context. At CONFIG-02 find the scoped main alert. Next.js also has a route-announcer alert, so a document-wide selector is ambiguous. At CONFIG-03 inspect the role and accessible name of the member selector. For CONFIG-06 find the recipient in Mailpit using the helper without printing the message or action link. A different identity cannot consume the invitation. An explicit recipient click opens the program. Look for 429 in sanitized network evidence if worker restarts trigger repeated sign-ins. Fix the preceding browser failure before changing any authentication policy.

### Experiment 32 · Prove retention

```sh
python3 scripts/compare-inventory.py
```

After a completed full suite, inspect [the saved 2B inventory](../scripts/phase2b-inventory.json). Compute the multiset difference between historical and current class/name pairs. A nonempty difference fails the gate even when the new total is higher. Compare the union of backend layers to backend-regression.xml. Compare both first browser and frontend XML files to their repeats. The runner separately checks stage exit codes. Never count repeated tests twice. See [current results](acceptance-report.md).

### Recorded results for Phase 2C on December 16, 2026

The full command and repeat regression passed 291 distinct cases. All 231 prior cases were present. The 229 backend cases include 91 unit, 5 migration, 8 constraint, 26 API, 67 security, 27 concurrency and 5 storage cases. All 43 Vitest and 19 Chromium cases passed. The two event component files also passed all 17 cases in each of Asia/Kolkata and America/New_York. Those reruns do not add distinct tests. See the [acceptance report](acceptance-report.md) for the initial defects, fixes, infrastructure checks and production limits.

## Phase 2D practice

### Experiment 33 · Reproduce a broken publication

Run `./scripts/test-acceptance.sh --category storage`. In [test_missing_approved_bytes_block_publication](../backend/tests/test_storage.py), observe the version after approval and the checksum before deletion. Compare a missing object with a failed metadata insert. In one case PostgreSQL has a valid record and storage needs recovery. In the other case only storage succeeded and rollback must retire the new orphan. Trace the validation branch in [lifecycle.fingerprint](../backend/app/modules/events/lifecycle.py) and the cleanup branch in [session](../backend/app/db/session.py). A stale hash and a missing object need different responses.

### Experiment 34 · Measure and recover

Run `./scripts/test-acceptance.sh` once. Review benchmark.json and listing-plan.txt in .artifacts. Divide requests by elapsed time to recover throughput. Compare the recursive union's actual rows with its estimate, then count SQL round trips. Look at database-unavailable.log, database-restore.log and database-recovery.log in sequence. A failed database probe should not expose a hostname, statement or credential. Refer to the [hardening report](phase-2d-acceptance.md) for results and measurement limits.

## 35. Trace a performance from catalog to campus

Follow the [entertainment laboratory](entertainment-engineering-walkthrough.md) and run the commands one at a time. For a compact database exercise use the following from the root.

```sh
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm --user 0 backend-tests pytest -q tests/test_program.py
```

Expect eight cases. Draw a timeline for two sessions starting together. Which lock prevents a double booking when they belong to different events? Compare test_concurrent_artist_reservations with test_concurrent_stage_reservations. A response alone is weak evidence. Find the final count and committed versions asserted by each test.

## 36. Debug a historical migration

Run ./scripts/test-acceptance.sh --category migration. Inspect test_approval_migration_retains_draft. A modern ORM flush can include server defaults in RETURNING even when you never assign them. The 0002 schema lacks program_config. Requesting only Event.id at insert time lets the test use the historical shape. The post-upgrade assertions still check the draft and category. See the [separate results](phase-2e-acceptance.md) for the failing and corrected runs.

## 37. Follow a browser failure

Run ./scripts/test-acceptance.sh for complete isolated execution. Look at the stage list in .artifacts/summary.json before reading logs. A stale log from an earlier run is possible until a stage finishes. For ENT-E2E-01 inspect the last successful artist search, then check whether the locator matched the rendered combobox. For ENT-E2E-03 compare the current URL with the URL the reviewer opened. Prefer waiting for a specific route to sleeping. Review the named tests and public projection in the [walkthrough](entertainment-engineering-walkthrough.md).

## Phase 3 execution

Follow the [discovery laboratory](phase-3-engineering-walkthrough.md). The entrypoint is `./scripts/test-acceptance.sh`. The current isolated stack uses a random campus-phase3 project with its own databases, Mailpit and media. The old shared acceptance project must never be used for Phase 3. Use `.artifacts/phase-3/acceptance/summary.json` to distinguish passed, failed and blocked stages. Historical commands and earlier reports describe their original runs only.
