"""Bounded HTTP benchmark for the isolated acceptance stack only."""
import asyncio
import json
import math
import os
import time
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import event, select, text
from app.core.config import settings
from app.core.testing import require_test_database
from app.db.session import Session, engine
from app.db.models import Category, User, Institution
from app.modules.events.public import discovery
from app.modules.events.schemas import PublicFilters

async def fixtures(count=600):
    if settings().app_env != "test":
        raise RuntimeError("Test environment required")
    require_test_database(settings().database_url)
    async with Session.begin() as db:
        if await db.scalar(text("SELECT current_database()"))!="campus_phase3_test": raise RuntimeError("Expected Phase 3")
        host=await db.scalar(select(Institution.id).where(Institution.slug=="acceptance-college"))
        creator=await db.scalar(select(User.id).where(User.email=="producer@example.org"))
        reviewer=await db.scalar(select(User.id).where(User.email=="reviewer@example.org"))
        cat=await db.scalar(select(Category.id).where(Category.name=="Debates"))
        tag="bench-"+uuid4().hex[:8]+"-"
        # Populate the read model directly, with a separate namespace and no live credentials.
        await db.execute(text("""
        INSERT INTO events(id,institution_id,created_by,title,slug,description,short_description,
          event_format,visibility,status,start_at,end_at,version,published_at)
        SELECT gen_random_uuid(),:host,:creator,'Campus festival '||g,:tag||g,
          repeat('Fictional student showcase. ',12),'A campus showcase','online',
          CASE WHEN g%5=4 THEN 'private' ELSE 'public' END,'published',
          now()+(1+g/10)*interval '1 day',now()+(2+g/10)*interval '1 day',4,now()
          FROM generate_series(0,cast(:count as integer)-1) g
        """),dict(host=host,creator=creator,tag=tag,count=count))
        root=await db.scalar(text("SELECT id FROM events WHERE slug=:slug"),dict(slug=tag+'0'))
        await db.execute(text("UPDATE events SET parent_event_id=:root WHERE slug=ANY(:slugs)"),
                         dict(root=root,slugs=[tag+str(i) for i in range(1,10)]))
        await db.execute(text("""INSERT INTO event_approval_requests
          (id,event_id,requested_by,reviewed_by,event_version,content_hash,status,reviewed_at)
          SELECT gen_random_uuid(),id,created_by,:reviewer,2,repeat('0',64),'approved',now()
          FROM events WHERE slug LIKE :prefix"""),dict(reviewer=reviewer,prefix=tag+"%"))
        await db.execute(text("""INSERT INTO event_categories SELECT id,:cat FROM events
          WHERE slug LIKE :prefix AND slug ~ '[02468]$'"""),dict(cat=cat,prefix=tag+"%"))
        await db.execute(text("""INSERT INTO event_schedules
          (id,event_id,title,schedule_type,start_at,end_at,exclusive_venue_use,display_order,status)
          SELECT gen_random_uuid(),id,'Workshop '||g,'online',start_at+g*interval '1 hour',
          start_at+(g+1)*interval '1 hour',false,g,'active' FROM events CROSS JOIN generate_series(1,4) g
          WHERE slug LIKE :prefix"""), dict(prefix=tag+"%"))
        media=await db.scalar(text("SELECT event_id FROM event_media LIMIT 1"))
        assert media and cat and root
        for table in ('events','event_approval_requests','event_categories','event_schedules'):
            await db.execute(text('ANALYZE '+table))
    return str(root),tag+"0-"+str(root),cat,str(media)

async def plans(cat):
    captured=[]
    def record(conn,cursor,sql,args,ctx,many):
        captured.append((sql,args))
    async with Session() as db:
        event.listen(engine.sync_engine,'before_cursor_execute',record)
        try:
            await discovery(db,PublicFilters(category_id=cat))
        finally:
            event.remove(engine.sync_engine,'before_cursor_execute',record)
        conn=await db.connection()
        result=[]
        for sql,args in captured:
            for explain in ('EXPLAIN ', 'EXPLAIN (ANALYZE,BUFFERS) '):
                rows=await conn.exec_driver_sql(explain+sql,args)
                result.extend(rows.scalars())
        Path('/artifacts/listing-plan.txt').write_text('\n'.join(result))
        print('Filtered page SQL statements',len(captured))

def counters():
    # cgroup v2 includes the HTTP client and server in the backend container.
    cpu=int(Path('/sys/fs/cgroup/cpu.stat').read_text().split()[1])
    return cpu/1e6,int(Path('/sys/fs/cgroup/memory.current').read_text())/1048576

async def main():
    root,key,cat,media=await fixtures()
    await plans(cat)
    urls={'listing':'/public/events','detail':'/public/events/'+key,
          'category':'/public/events?category_id='+str(cat),'children':f'/events/{root}/sub-events',
          'sessions':f'/events/{root}/schedules','dashboard':'/users/me/organized-events?limit=100',
          'media':f'/events/{media}/media'}
    rows=[]
    async with httpx.AsyncClient(base_url='http://backend:8000/api/v1/',timeout=15) as client:
        login=await client.post('auth/login',json=dict(email='producer@example.org',password='acceptance-producer-123'))
        assert login.status_code==200
        for url in urls.values():
            r=await client.get(url)
            assert r.status_code==200 and r.json(),url
        print('Visible CPUs',os.cpu_count(),'CPU limit',Path('/sys/fs/cgroup/cpu.max').read_text().strip(),'memory limit',Path('/sys/fs/cgroup/memory.max').read_text().strip())
        for workers in (1,4,8):
            samples={name:[] for name in urls}
            errors=[]
            async def worker(index):
                paths=list(urls)
                for n in range(280//workers):
                    name=paths[(n+index)%len(paths)]
                    start=time.perf_counter()
                    try:
                        response=await client.get(urls[name])
                        if response.status_code!=200: errors.append(response.status_code)
                    except httpx.TransportError:
                        errors.append('transport')
                    samples[name].append((time.perf_counter()-start)*1000)
            cpu,mem=counters()
            t=time.perf_counter()
            await asyncio.gather(*(worker(i) for i in range(workers)))
            elapsed=time.perf_counter()-t
            end,rss=counters()
            def percentiles(values):
                return [round(sorted(values)[math.ceil(q*len(values))-1],2) for q in (.50,.95,.99)]
            row=dict(workers=workers,requests=280,rps=round(280/elapsed,1),
                     cpu_cores=round((end-cpu)/elapsed,2),memory_mib=[round(mem),round(rss)],
                     errors=len(errors),ms=percentiles(sum(samples.values(),[])),
                     paths={k:percentiles(v) for k,v in samples.items()})
            print(row)
            rows.append(row)
        from scripts.discovery_benchmark import measure
        await measure(client,cat,fixtures,counters)
    Path('/artifacts/benchmark.json').write_text(json.dumps(rows,indent=2))
    await engine.dispose()
    assert not any(r['errors'] for r in rows)

if __name__=='__main__':
    asyncio.run(main())
