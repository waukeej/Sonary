import re
from diary.queries import SORTS
from diary.services import MOODS

STR = dict(type='string')
BOOL = dict(type='boolean')
ID = dict(type='integer', format='int64', minimum=1)
FILE = dict(type='string', format='binary')
URL = dict(type='string', nullable=True)
PRIVACY = dict(type='string',enum=['public','private'])
IDS = dict(type='array',items=ID,minItems=1,maxItems=100,example=[1,2])
PAGE = dict(page=dict(type='integer',minimum=1,maximum=1000000,default=1),
            page_size=dict(type='integer',minimum=1,maximum=100,default=20))
FILTERS = dict(mood=dict(type='string',enum=list(MOODS)),date_from=dict(type='string',format='date'),
               date_to=dict(type='string',format='date'))
PROFILE = dict(username=dict(type='string',minLength=3,maxLength=12), display_name=STR,city=STR,
               bio=dict(type='string',maxLength=1000),profile_visibility=PRIVACY)
TRACK = dict(title=dict(type='string',maxLength=150,example='Evening'),
             artist=dict(type='string',maxLength=100), privacy=PRIVACY,
             short_description=dict(type='string',description='Optional, up to 150 words.'),
             full_description=dict(type='string',description='Optional, up to 1000 words.'),
             mood=FILTERS['mood'],entry_date=FILTERS['date_from'],entry_time=dict(type='string',example='19:30'),
             rating=dict(type='integer',minimum=0,maximum=10))
PLAYLIST = dict(title=dict(type='string',maxLength=255,example='Favorites'),
                description=dict(type='string',description='Up to 50 words.'),privacy=PRIVACY)


def obj(fields, *required):
    return dict(type='object',properties=fields,additionalProperties=False,
                **({'required':list(required)} if required else {}))


def ref(name):
    return {'$ref':'#/components/schemas/'+name}


def page(name):
    return obj(dict(items=dict(type='array',items=ref(name)),page=ID,page_size=ID,has_more=BOOL))


def schemas():
    return {
        'Profile':obj(dict(PROFILE,user_id=ID,avatar_url=URL)),
        'Track':obj(dict(TRACK,track_id=ID,user_id=ID,liked=BOOL,audio_available=BOOL,
                         entry_date=dict(TRACK['entry_date'],nullable=True),
                         entry_time=dict(TRACK['entry_time'],nullable=True),
                         audio_url=URL,cover_url=URL,duration_seconds=dict(type='number',nullable=True))),
        'TrackPage':page('Track'),
        'Playlist':obj(dict(PLAYLIST,playlist_id=ID,user_id=ID,cover_url=URL,system_key=URL)),
        'PlaylistPage':page('Playlist'),
        'Detail':obj(dict(PLAYLIST,playlist_id=ID,user_id=ID,cover_url=URL,system_key=URL,tracks=ref('TrackPage'))),
        'Security':obj(dict(enabled=BOOL,primary=URL,methods=dict(type='array',items=STR),
                            telegram_linked=BOOL,telegram_available=BOOL)),
        'Deleted':obj(dict(deleted=BOOL)), 'Like':obj(dict(track_id=ID,liked=BOOL)),
        'Membership':obj(dict(track_ids=IDS)),
        'Linked':obj(dict(status=STR,language=URL)),
        'Connection':obj(dict(connection=dict(type='object',nullable=True,properties=dict(language=URL,
            security_notifications_enabled=BOOL,notifications_enabled=BOOL,two_factor_enabled=BOOL,is_primary=dict(BOOL,nullable=True))))),
        'Error':dict(type='object',properties=dict(success=dict(type='boolean',enum=[False]),
            error=obj(dict(code=STR,message=STR,fields=dict(type='object',additionalProperties=STR)),'code','message')),
            example={'success':False,'error':{'code':'NOT_FOUND','message':'Not Found'}})
    }


def content(schema, mime='application/json'):
    return {mime:dict(schema=schema)}


def body(name, method):
    multipart = {}
    required = ()
    if name == 'tracks':
        fields, multipart = TRACK, dict(trackFile=FILE,cover=FILE)
        if method == 'POST':
            required = ('trackFile',)
    elif name == 'playlists':
        fields, multipart = dict(PLAYLIST,track_ids=IDS), dict(playlistCover=FILE)
        if method == 'POST':
            required = ('title',)
    elif name == 'me':
        fields, multipart = PROFILE, dict(avatar=FILE)
    elif name == 'link':
        fields = dict(telegram_id=ID,payload=dict(type='string',pattern='^[A-Za-z0-9_-]{43}$',writeOnly=True),
                      first_name=URL,username=URL,language_code=URL)
        required = ('telegram_id','payload')
    else:
        fields, required = dict(track_ids=IDS), ('track_ids',)
    formats = {} if 'trackFile' in required else content(obj(fields,*required))
    if multipart:
        formats.update(content(obj(dict(fields,**multipart),*required),'multipart/form-data'))
    return dict(required=True,content=formats)


ERRORS = {400:'Bad request or CSRF failure',401:'Authentication required',403:'Insufficient permission',
          404:'Not found or private',405:'Method not allowed',409:'Conflict',413:'Body too large',
          415:'Unsupported content type',416:'Range not satisfiable',422:'Invalid fields',
          429:'Rate limited',500:'Internal error'}


def operation(app, rule, method):
    name = rule.endpoint.split('.')[-1]
    scope = getattr(app.view_functions[rule.endpoint],'scope',None)
    params = [{'name':k,'in':'path','required':True,'schema':ID} for k in sorted(rule.arguments)]
    query = {}
    if method == 'GET' and name in ('likes','playlists','tracks') and not (name=='tracks' and rule.arguments):
        query.update(PAGE)
        if not rule.arguments and name != 'likes':
            query.update(FILTERS)
            if name == 'tracks':
                query['sort'] = dict(type='string',enum=list(SORTS))
    params.extend({'name':k,'in':'query','schema':v} for k,v in query.items())
    if name in ('connection','audio'):
        params.append({'in':'header','name':'Range' if name=='audio' else 'X-Telegram-ID',
                       'schema':STR,'required':name=='connection'})
    created = method=='POST' and name in ('tracks','playlists')
    result = {'tracks':'Track' if rule.arguments or created else 'TrackPage',
              'playlists':'Detail' if rule.arguments or created else 'PlaylistPage',
              'user':'Profile','me':'Profile','security_status':'Security','like':'Like',
              'likes':'TrackPage','link':'Linked','connection':'Connection',
              'add_tracks':'Membership','remove_track':'Membership'}.get(name)
    if method=='DELETE' and name in ('tracks','playlists'):
        result='Deleted'
    if result:
        response=content(obj(dict(success=dict(type='boolean',enum=[True]),data=ref(result)),'success','data'))
    elif name=='audio':
        response={**content(FILE,'audio/mpeg'),**content(FILE,'audio/wav')}
    else:
        response=content(FILE,'image/png')
    responses={'201' if created else '200':dict(description='Success',content=response)}
    if name=='audio':
        responses['206']=dict(description='Partial content',content=response)
    for code,desc in ERRORS.items():
        if code!=416 or name=='audio':
            responses[str(code)]=dict(description=desc,content=content(ref('Error')))
    auth={'Service':[]} if scope else {'Session':[]}
    if not scope and method!='GET':
        auth['CSRF']=[]
    op=dict(tags=[rule.rule.split('/')[3]],parameters=params,responses=responses,security=[auth],
            summary=method+' '+rule.rule.replace('<int:', '{').replace('>','}'))
    if scope:
        op['description']='Service only, no cookies. Required scope '+scope+'. Never enter production credentials here.'
    if method in ('POST','PATCH'):
        op['requestBody']=body(name,method)
    return op


def specification(app):
    paths={}
    for rule in app.url_map.iter_rules():
        if rule.endpoint.split('.')[0] not in ('v1','telegram_internal'):
            continue
        path=re.sub(r'<int:(\w+)>',r'{\1}',rule.rule)
        paths[path]={m.lower():operation(app,rule,m) for m in sorted(rule.methods-{'HEAD','OPTIONS'})}
    schemes={'Session':{'type':'apiKey','in':'cookie','name':app.config['SESSION_COOKIE_NAME']},
             'CSRF':{'type':'apiKey','in':'header','name':'X-CSRFToken'},
             'Service':dict(type='http',scheme='bearer')}
    return dict(openapi='3.0.3', info=dict(title='Sonary API',version='1.0.0',description=(
        'Sign in on the website, including 2FA. Swagger obtains CSRF from GET /auth/csrf. '
        'Use multipart for MP3/WAV up to 80 MiB (title or embedded title), PNG/JPEG/WebP up to 5 MiB. '
        'Repeat track_ids for multipart. PATCH updates supplied fields only. Playlist track_ids add entries. '
        'Example response: `{"success":true,"data":{"track_id":15,"liked":true}}`.')),
        paths=paths,components=dict(schemas=schemas(),securitySchemes=schemes))
