"""Owner-authorized installed-app OAuth; never reuses the chat connector's tokens."""
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError,URLError
from pathlib import Path
import json,time,os,secrets,hashlib,base64,mimetypes,subprocess,tempfile,threading

class NotConnected(Exception): pass
class Drive:
    def __init__(self,state,origin):
        self.state=Path(state);self.origin=origin;self.pending={}
        self.status_lock=threading.Lock()
    def load(self,name):
        p=self.state/name
        return json.loads(p.read_text()) if p.exists() else {}
    def save(self,name,value):
        p=self.state/name;tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(value));tmp.chmod(0o600);os.replace(tmp,p)
    def configured(self): return bool(self.load('drive-token.json').get('refresh_token'))
    def token_signature(self):
        values=[self.load(name) for name in ('drive-client.json','drive-token.json')]
        return hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()
    def record_status(self,state):
        self.save('drive-status.json',{'state':state,'checkedAt':time.time(),'signature':self.token_signature()})
    def connection_status(self):
        if not self.configured():return {'state':'not_connected'}
        status=self.load('drive-status.json')
        if status.get('signature')==self.token_signature() and time.time()-status.get('checkedAt',0)<300:
            return {'state':status['state']}
        if self.status_lock.acquire(blocking=False):
            def check():
                try:
                    self.token_request({'refresh_token':self.load('drive-token.json')['refresh_token'],'grant_type':'refresh_token'},timeout=8)
                except NotConnected:
                    pass
                except (URLError,TimeoutError,OSError,ValueError):
                    self.record_status('unavailable')
                finally:
                    self.status_lock.release()
            threading.Thread(target=check,name='drive-status',daemon=True).start()
        return {'state':'checking'}
    def configure(self,obj):
        client=obj.get('installed',{})
        if not client.get('client_id','').endswith('.apps.googleusercontent.com') or not client.get('client_secret'): raise ValueError('Нужен JSON OAuth-клиента типа Desktop app')
        self.save('drive-client.json',{'client_id':client['client_id'],'client_secret':client['client_secret']})
    def auth_url(self):
        c=self.load('drive-client.json')
        if not c: raise NotConnected('Сначала загрузите JSON OAuth-клиента Google')
        state=secrets.token_urlsafe(32);verifier=secrets.token_urlsafe(64);self.pending[state]=(verifier,time.time())
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        return 'https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(dict(client_id=c['client_id'],redirect_uri=self.origin+'/oauth/callback',response_type='code',scope='https://www.googleapis.com/auth/drive',access_type='offline',prompt='consent',state=state,code_challenge=challenge,code_challenge_method='S256'))
    def token_request(self,values,timeout=35):
        c=self.load('drive-client.json');values.update(c)
        req=Request('https://oauth2.googleapis.com/token',data=urlencode(values).encode(),headers={'Content-Type':'application/x-www-form-urlencoded'})
        try:
            with urlopen(req,timeout=timeout) as r: data=json.load(r)
        except HTTPError as e:
            try:error=json.loads(e.read()).get('error')
            except (ValueError,UnicodeError):error=None
            self.record_status('reauth_required' if error in ('invalid_grant','invalid_client','unauthorized_client') else 'unavailable')
            raise NotConnected('Google отклонил подключение. Подключите аккаунт заново.') from None
        old=self.load('drive-token.json');data['refresh_token']=data.get('refresh_token',old.get('refresh_token'));data['expires_at']=time.time()+data.get('expires_in',3600)-90;self.save('drive-token.json',data);self.record_status('connected');return data['access_token']
    def callback(self,query):
        state=query.get('state',[''])[0];pair=self.pending.pop(state,None)
        if not pair or time.time()-pair[1]>600: raise ValueError('Сессия подключения истекла. Откройте подключение заново.')
        if query.get('error'): raise ValueError('Подключение Google отменено')
        return self.token_request(dict(code=query['code'][0],code_verifier=pair[0],redirect_uri=self.origin+'/oauth/callback',grant_type='authorization_code'))
    def token(self):
        t=self.load('drive-token.json')
        if not t.get('refresh_token'): raise NotConnected('Google Drive не подключён к локальному сервису')
        if t.get('expires_at',0)>time.time(): return t['access_token']
        return self.token_request(dict(refresh_token=t['refresh_token'],grant_type='refresh_token'))
    def request(self,path,method='GET',data=None,headers=None,upload=False,version='v3'):
        if version not in ('v2','v3'):raise ValueError('Недопустимая версия Drive API')
        base='https://www.googleapis.com/'+('upload/' if upload else '')+'drive/'+version+'/'
        req=Request(base+path,data=data,method=method,headers={'Authorization':'Bearer '+self.token(),**(headers or {})})
        try:
            for attempt in range(3 if method=='GET' else 1):
                try:
                    with urlopen(req,timeout=90) as r:
                        raw=r.read();head=dict(r.headers)
                        return raw,head
                except (URLError,TimeoutError) as e:
                    if attempt==2 or method!='GET':raise NotConnected('Сетевая ошибка Google Drive. Проверьте соединение и повторите операцию; успешное сохранение пока не подтверждено.') from None
                    time.sleep(attempt+1)
        except HTTPError as e:
            if e.code==412: raise ValueError('Конфликт: облачный файл изменился во время сохранения') from None
            try:
                error=json.loads(e.read()).get('error',{});reasons={x.get('reason') for x in error.get('errors',[])}|{x.get('reason') for x in error.get('details',[])}
            except Exception:reasons=set()
            if reasons & {'accessNotConfigured','SERVICE_DISABLED'}:raise NotConnected('Google Drive API выключен в Google Cloud. Откройте библиотеку API своего проекта и включите Google Drive API.') from None
            if e.code==401:
                self.record_status('reauth_required')
                raise NotConnected('Разрешение Google Drive истекло. Подключите аккаунт заново.') from None
            raise ValueError('Google Drive: ошибка '+str(e.code)+'. Файл не отмечен как синхронизированный.') from None
    def metadata(self,id,with_etag=True):
        raw,headers=self.request('files/'+id+'?'+urlencode({'fields':'id,name,mimeType,size,modifiedTime,version,md5Checksum,parents,trashed','supportsAllDrives':'true'}));meta=json.loads(raw)
        if not with_etag:return meta,None
        # v3 no longer exposes resource etags. Fetch the supported v2 validator
        # and ensure both observations describe the same resource version.
        legacy,_=self.request('files/'+id+'?fields=id,etag,version&supportsAllDrives=true',version='v2');legacy=json.loads(legacy)
        if str(legacy.get('version'))!=str(meta.get('version')):raise ValueError('Конфликт: версия Drive изменилась во время чтения')
        return meta,legacy.get('etag')
    def download(self,id): return self.request('files/'+id+'?alt=media&supportsAllDrives=true')[0]
    def update(self,id,raw,etag):
        if not etag: raise ValueError('Drive не вернул ETag: безопасное сохранение остановлено')
        mime=self.metadata(id)[0].get('mimeType','application/octet-stream')
        self.conditional_write(id,raw,etag,mime)
        actual=self.download(id)
        if hashlib.sha256(actual).digest()!=hashlib.sha256(raw).digest(): raise ValueError('Обратная проверка Drive не совпала; локальный оригинал не заменён')
        return self.metadata(id)[0]
    def conditional_write(self,id,raw,etag,mime):
        # The macOS urllib transport intermittently closes PUT responses before
        # their status arrives. curl uses the system transport; credentials are
        # passed on stdin only, never process arguments or persistent files.
        with tempfile.TemporaryDirectory(prefix='drive-write-',dir=self.state) as directory:
            folder=Path(directory);body=folder/'body';response=folder/'response';body.write_bytes(raw);body.chmod(0o600)
            q=lambda value:json.dumps(value,ensure_ascii=False)
            config='\n'.join(['url = '+q('https://www.googleapis.com/upload/drive/v2/files/'+id+'?uploadType=media&supportsAllDrives=true'),'request = "PUT"','header = '+q('Authorization: Bearer '+self.token()),'header = '+q('If-Match: '+etag),'header = '+q('Content-Type: '+mime),'data-binary = '+q('@'+str(body)),'output = '+q(str(response)),'write-out = "%{http_code}"','connect-timeout = 20','max-time = 90'])
            try:r=subprocess.run(['/usr/bin/curl','--silent','--show-error','--config','-'],input=config,text=True,capture_output=True,timeout=95)
            except subprocess.TimeoutExpired:raise NotConnected('Время сохранения Drive истекло. Требуется проверка облачной версии.') from None
            status=r.stdout.strip()
            if status=='412':raise ValueError('Конфликт: облачный файл изменился во время сохранения')
            if r.returncode or not status.isdigit():raise NotConnected('Сетевая ошибка сохранения Drive. Результат записи требует проверки; повторная отправка автоматически не выполняется.')
            if int(status)>=400:raise ValueError('Google Drive: ошибка сохранения '+status)
    def children(self,id):
        result=[];page=None
        while True:
            params={'q':"'%s' in parents and trashed=false"%id,'fields':'nextPageToken,files(id,name,mimeType,size,modifiedTime,parents)','pageSize':1000,'supportsAllDrives':'true','includeItemsFromAllDrives':'true'}
            if page:params['pageToken']=page
            raw,_=self.request('files?'+urlencode(params));obj=json.loads(raw);result+=obj.get('files',[]);page=obj.get('nextPageToken')
            if not page:return result
    def folder(self,parent,name):
        matches=[f for f in self.children(parent) if f['name']==name and f['mimeType']=='application/vnd.google-apps.folder']
        if len(matches)>1:raise ValueError('В Drive несколько одноимённых папок: '+name)
        if matches:return matches[0]['id']
        raw,_=self.request('files?fields=id','POST',json.dumps({'name':name,'mimeType':'application/vnd.google-apps.folder','parents':[parent]}).encode(),{'Content-Type':'application/json'})
        return json.loads(raw)['id']
    def create_file(self,parent,name,content):
        boundary='osr-'+secrets.token_hex(16);meta=json.dumps({'name':name,'parents':[parent]}).encode()
        mime=mimetypes.guess_type(name)[0] or 'application/octet-stream'
        body=b'--'+boundary.encode()+b'\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'+meta+b'\r\n--'+boundary.encode()+b'\r\nContent-Type: '+mime.encode()+b'\r\n\r\n'+content+b'\r\n--'+boundary.encode()+b'--'
        raw,_=self.request('files?uploadType=multipart&fields=id','POST',body,{'Content-Type':'multipart/related; boundary='+boundary},upload=True);id=json.loads(raw)['id']
        if hashlib.sha256(self.download(id)).digest()!=hashlib.sha256(content).digest():raise ValueError('Загруженный файл не прошёл обратную проверку')
        return self.metadata(id)[0]
