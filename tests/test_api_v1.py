import io
import secrets
import pytest
from werkzeug.security import generate_password_hash
from auth import telegram_delivery
from test_auth import setup
from test_security import login, post, PASSWORD
from diary_fixtures import wav_bytes, png_bytes

API = '/api/v1'
BOT = API+'/internal/telegram'


@pytest.fixture
def env(setup,tmp_path,monkeypatch):
    app,client,db=setup
    for table in ('user_security','security_challenges','security_recovery_codes','telegram_connections'):
        db.execute(f'CREATE TEMP TABLE {table} (LIKE public.{table} INCLUDING ALL) ON COMMIT DROP')
    db.execute('SET LOCAL search_path TO pg_temp, pg_catalog')
    app.config.update(SONARY_SERVICE_TOKEN=secrets.token_urlsafe(32),
        SONARY_SERVICE_SCOPES={'telegram:connection','telegram:link'},API_DOCS_ENABLED=True,
        BOT_TOKEN='test-only',AVATAR_FOLDER=str(tmp_path/'avatar'),TRACK_AUDIO_FOLDER=str(tmp_path/'audio'),
        TRACK_COVER_FOLDER=str(tmp_path/'cover'),PLAYLIST_COVER_FOLDER=str(tmp_path/'playlist'))
    monkeypatch.setattr(telegram_delivery,'deliver',lambda *a,**kw: False)
    for name in ['secureuser','second']:
        db.execute("INSERT INTO users(username,email,password_hash) VALUES(%s,%s,%s)",
                   (name,name+'@example.test',generate_password_hash(PASSWORD)))
    assert login(client).status_code==200
    return app,client,db


def send(c,method,path,**kwargs):
    token=c.get('/auth/csrf').json['csrf_token']
    return c.open(API+path,method=method,headers={'X-CSRFToken':token},**kwargs)


def test_access(env):
    app,c,db=env
    guest=app.test_client()
    assert guest.get(API+'/tracks').status_code==401
    assert guest.post(API+'/tracks').status_code==401
    assert c.get(API+'/missing').status_code==404
    assert c.get(API+'/missing').json['success'] is False
    assert c.post(API+'/users/me').status_code==405
    assert c.patch(API+'/users/me',json={'city':'x'}).json['error']['code']=='CSRF_FAILED'
    for field in ('email','role','password_hash','two_factor_enabled','user_id'):
        assert send(c,'PATCH','/users/me',json={field:'x'}).status_code==422
    me=send(c,'PATCH','/users/me',json={'profile_visibility':'private','city':'City'}).json['data']
    assert me['city']=='City'
    other=app.test_client()
    assert post(other,'/auth/login',identity='second',password=PASSWORD).status_code==200
    path=API+'/users/'+str(me['user_id'])
    assert other.get(path).status_code==404
    assert send(c,'PATCH','/users/me',json={'profile_visibility':'public'}).status_code==200
    assert 'email' not in other.get(path).json['data']
    assert set(c.get(API+'/security/status').json['data'])=={'enabled','primary','methods','telegram_linked','telegram_available'}
    assert c.get('/settings/security').status_code!=200
    assert post(c,'/settings/security/gate',step='password',action='overview',method='',password=PASSWORD).json['verified']
    assert c.get('/settings/security').status_code==200
    post(c,'/auth/logout')
    db.execute("UPDATE user_security SET two_factor_enabled=true,primary_2fa_method='telegram'")
    assert login(c).json['requires_2fa']
    assert c.get(API+'/users/me').status_code==401


def test_tracks(env,tmp_path):
    app,c,db=env
    other=app.test_client()
    assert post(other,'/auth/login',identity='second',password=PASSWORD).status_code==200
    assert send(c,'POST','/tracks',data={'trackFile':(io.BytesIO(b'invalid'),'bad.wav')}).status_code==422
    assert c.get(API+'/tracks').json['data']['items']==[]
    result=send(c,'POST','/tracks',data={'title':'Song','trackFile':(io.BytesIO(wav_bytes()),'song.wav'),
                                          'cover':(io.BytesIO(png_bytes()),'c.png')})
    assert result.status_code==201
    key=result.json['data']['track_id']
    track=f'/tracks/{key}'
    assert send(c,'PATCH',track,json={'rating':7,'mood':'calm'}).json['data']['rating']==7
    assert c.get(API+'/tracks?sort=best&mood=calm&page_size=1').json['data']['items'][0]['track_id']==key
    assert c.get(API+'/tracks?page_size=101').status_code==422
    for suffix in ('','/audio','/cover'):
        assert other.get(API+track+suffix).status_code==404
    assert send(other,'DELETE',track).status_code==404
    assert send(other,'PUT',track+'/like').status_code==404
    res=c.get(API+track+'/audio',headers={'Range':'bytes=0-9'})
    assert res.status_code==206 and len(res.data)==10
    res.close()
    res=c.get(API+track+'/cover')
    assert res.mimetype=='image/png'
    res.close()
    for _ in range(2):
        assert send(c,'PUT',track+'/like').json['data']['liked']
    assert len(c.get(API+'/users/me/likes').json['data']['items'])==1
    assert not send(c,'DELETE',track+'/like').json['data']['liked']
    assert c.get(API+track).json['data']['audio_available']
    next((tmp_path / 'audio').glob('*.wav')).unlink()
    unavailable = c.get(API+track).json['data']
    assert not unavailable['audio_available'] and unavailable['audio_url'] is None
    assert c.get(API+track+'/audio').status_code == 404
    assert send(c,'DELETE',track).status_code==200
    assert not [p for p in tmp_path.rglob('*') if p.is_file()]


def test_playlists(env):
    app,c,db=env
    keys=[send(c,'POST','/tracks',data={'title':t,'trackFile':(io.BytesIO(wav_bytes()),'a.wav')}).json['data']['track_id'] for t in ('A','B')]
    res=send(c,'POST','/playlists',json={'title':'P'})
    assert res.status_code==201
    path='/playlists/'+str(res.json['data']['playlist_id'])
    assert send(c,'PATCH',path,json={'title':'New','privacy':'public'}).json['data']['title']=='New'
    assert send(c,'POST',path+'/tracks',json={'track_ids':keys}).status_code==200
    assert len(c.get(API+path).json['data']['tracks']['items'])==2
    other=app.test_client()
    post(other,'/auth/login',identity='second',password=PASSWORD)
    assert not other.get(API+path).json['data']['tracks']['items']
    assert send(other,'POST','/playlists',json={'title':'P','track_ids':keys}).status_code==422
    assert send(c,'DELETE',path+'/tracks/'+str(keys[0])).status_code==200
    assert send(c,'DELETE',path).status_code==200
    liked=next(i for i in c.get(API+'/playlists').json['data']['items'] if i['system_key']=='liked')
    assert send(c,'DELETE','/playlists/'+str(liked['playlist_id'])).status_code==403


def test_service(env):
    app,c,db=env
    bot=app.test_client(use_cookies=False)
    headers={'Authorization':'Bearer '+app.config['SONARY_SERVICE_TOKEN']}
    assert bot.get(API+'/users/me',headers=headers).status_code==401
    assert bot.get(BOT+'/connection',headers={'Authorization':'Bearer bad'}).status_code==401
    assert c.get(BOT+'/connection',headers=headers).status_code==403
    assert post(c,'/settings/security/gate',step='password',action='overview',method='',password=PASSWORD).json['verified']
    raw=post(c,'/settings/security/telegram/link',language='en').json['url'].split('=')[1]
    def consume():
        return bot.post(BOT+'/link/consume',headers=headers,json={'payload':raw,'telegram_id':5000000001})
    app.config['SONARY_SERVICE_SCOPES'].remove('telegram:link')
    assert consume().status_code==403
    app.config['SONARY_SERVICE_SCOPES'].add('telegram:link')
    assert consume().json['data']['status']=='linked'
    assert consume().status_code==404
    conn=bot.get(BOT+'/connection',headers={**headers,'X-Telegram-ID':'5000000001'}).json['data']['connection']
    assert conn['language']=='en' and not conn['two_factor_enabled']
    assert 'telegram_id' not in conn and 'user_id' not in conn


def test_limits_docs(env):
    app,c,db=env
    db.execute('DELETE FROM pg_temp.user_security')
    assert c.get('/api/docs').status_code==200
    assert sum(map(len,c.get('/api/openapi.json').json['paths'].values()))==25
    app.config['API_DOCS_ENABLED']=False
    assert c.get('/api/docs').status_code==404
    for _ in range(60):
        assert c.get(API+'/security/status').status_code==200
    assert c.get(API+'/security/status').status_code==429
    assert db.execute('SELECT count(*) AS n FROM pg_temp.user_security').fetchone()['n'] == 0

def test_bot_over_http(env):
    """Call the installed bot against only the two isolated Flask endpoints."""
    from pathlib import Path
    from threading import Thread
    from werkzeug.serving import make_server
    import subprocess
    import json
    from werkzeug.exceptions import NotFound
    app,c,_ = env
    root = Path(__file__).resolve().parents[1]
    bot = root / 'SonaryBot' if (root / 'SonaryBot').is_dir() else root.parent / 'SonaryBot'
    python = bot/'.venv/Scripts/python.exe'
    if not python.is_file():
        pytest.skip('Requires the sibling SonaryBot environment')
    assert post(c,'/settings/security/gate',step='password',action='overview',method='',password=PASSWORD).json['verified']
    raw = post(c,'/settings/security/telegram/link',language='en').json['url'].split('=')[1]
    def limited(environ,start_response):
        if not environ['PATH_INFO'].startswith(BOT+'/'):
            return NotFound()(environ,start_response)
        return app(environ,start_response)
    with make_server('127.0.0.1',0,limited) as server:
        thread = Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            code = """
import os,sys,json
from types import SimpleNamespace
from script import screen, TEXT
from sonary_api import account
os.environ['SONARY_SERVICE_TOKEN'],os.environ['SONARY_API_URL'],raw=json.load(sys.stdin)
user=SimpleNamespace(id=5000000002,username=None,first_name='Test',language_code='en')
assert account(user.id) is None
assert screen(user,'start',raw)[0]==TEXT['linked'][1]
assert screen(user,'start',raw)[0]==TEXT['expired'][1]
assert account(user.id)['notifications_enabled']
assert 'Security alerts' in screen(user,'notifications')[0]
assert 'Telegram 2FA' in screen(user,'security')[0]
"""
            values=[app.config['SONARY_SERVICE_TOKEN'],f'http://127.0.0.1:{server.server_port}/api/v1',raw]
            result=subprocess.run([python,'-X','utf8','-c',code],input=json.dumps(values),cwd=bot,
                                  capture_output=True,text=True,timeout=25)
            assert result.returncode==0, result.stderr[-350:]
        finally:
            server.shutdown()
            thread.join(3)


def test_api_validation_and_files(env):
    app,c,db=env
    res=send(c,'PATCH','/users/me',data={'avatar':(io.BytesIO(png_bytes()),'pic.png')})
    assert res.status_code==200
    with c.get(res.json['data']['avatar_url']) as avatar:
        assert avatar.mimetype=='image/png'
    p=send(c,'POST','/playlists',data={'title':'Cover','playlistCover':(io.BytesIO(png_bytes()),'a.png')})
    with c.get(p.json['data']['cover_url']) as cover:
        assert cover.mimetype=='image/png'
    res=send(c,'PATCH','/users/me',json={'bio':'x'*270000})
    assert res.status_code==413 and not res.json['success']
    assert send(c,'PATCH','/tracks/0',json={'title':'invalid'}).status_code==404
    assert send(c,'POST','/playlists',json={'title':'test','track_ids':[True]}).status_code==422
    assert send(c,'POST','/playlists',json={'title':'test','track_ids':['999999999999']}).status_code==422
