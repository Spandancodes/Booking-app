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
            from app.modules.artists.models import Artist
            portraits=list(await db.scalars(select(Artist).where(Artist.storage_key.is_not(None),Artist.status=="verified")))
            assert portraits
            for artist in portraits:
                with urlopen(f'http://frontend:3000/api/v1/artists/{artist.id}/image',timeout=10) as response:
                    assert response.read()==store.read(artist.storage_key,artist.checksum)
            print("Verified artist portraits",len(portraits))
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
