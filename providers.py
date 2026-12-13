"""Replaceable OpenAI-compatible HTTP adapters. Keys stay in server memory."""
import json, urllib.request, urllib.error, urllib.parse, uuid, base64

class ProviderError(Exception): pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None

def validate_base(value):
    value=value.strip().rstrip('/')
    u=urllib.parse.urlparse(value)
    if u.username or u.password or u.query or u.fragment:
        raise ValueError('API 주소에 인증정보나 쿼리를 넣지 마세요.')
    if u.scheme!='https' and not (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1','::1')):
        raise ValueError('API는 HTTPS 주소 또는 로컬 서버 주소를 사용하세요.')
    if not u.hostname: raise ValueError('API 주소를 확인하세요.')
    return value

def request(base,path,key,body,content_type):
    headers={'Content-Type':content_type,'Accept':'application/json'}
    if key: headers['Authorization']='Bearer '+key
    req=urllib.request.Request(validate_base(base)+path,data=body,headers=headers,method='POST')
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=180) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        # Provider errors may echo credentials or request content. Keep those private.
        raise ProviderError(f'AI 서비스가 HTTP {e.code} 오류를 반환했어요. API 주소·모델·키·사용 한도를 확인하세요.') from None
    except (urllib.error.URLError,TimeoutError):
        raise ProviderError('AI 서비스에 연결하지 못했어요. 저장한 자료는 유지돼요. 연결을 확인한 뒤 다시 시도하세요.') from None

def json_reply(text):
    s=text.strip()
    if s.startswith('```'):
        s=s.split('\n',1)[1].rsplit('```',1)[0]
    try:return json.loads(s)
    except (ValueError,TypeError):raise ProviderError('AI 응답이 JSON 형식이 아니에요. 구조화된 JSON을 지원하는 모델을 선택하거나 JSON 가져오기를 사용하세요.') from None

def chat(config,prompt,image=None):
    if not config.get('model'):raise ProviderError('해설 모델 이름을 먼저 설정하세요.')
    content=[{'type':'text','text':prompt}]
    if image is not None:
        content.append({'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(image).decode()}})
    if config.get('protocol','responses')=='responses':
        inputs=[{'type':'input_text','text':prompt}]
        if image is not None:inputs.append({'type':'input_image','image_url':'data:image/png;base64,'+base64.b64encode(image).decode()})
        body={'model':config['model'],'input':[{'role':'user','content':inputs}]}
        r=request(config['base_url'],'/responses',config.get('key',''),json.dumps(body).encode(),'application/json')
        text=''.join(c.get('text','') for o in r.get('output',[]) for c in o.get('content',[]) if c.get('type')=='output_text')
        if not text:raise ProviderError('AI 응답에 해설 텍스트가 없어요. 모델과 API 형식을 확인하세요.')
        return json_reply(text)
    body={'model':config['model'],'messages':[{'role':'user','content':content if image else prompt}]}
    r=request(config['base_url'],'/chat/completions',config.get('key',''),json.dumps(body).encode(),'application/json')
    try:return json_reply(r['choices'][0]['message']['content'])
    except (KeyError,IndexError,TypeError):raise ProviderError('이 서비스의 응답 형식이 Chat Completions와 호환되지 않아요.') from None

def transcribe(config,filename,data,mime):
    if not config.get('audio_model'):raise ProviderError('음성 인식 모델 이름을 먼저 설정하세요.')
    boundary='study'+uuid.uuid4().hex
    body=(f'--{boundary}\r\nContent-Disposition: form-data; name="model"\r\n\r\n{config["audio_model"]}\r\n'
          f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n').encode()
    body+=data+f'\r\n--{boundary}--\r\n'.encode()
    r=request(config.get('audio_base_url') or config['base_url'],'/audio/transcriptions',config.get('audio_key') or (config.get('key','') if (config.get('audio_base_url') or config['base_url'])==config['base_url'] else ''),body,'multipart/form-data; boundary='+boundary)
    if not isinstance(r.get('text'),str):raise ProviderError('음성 인식 응답에 text가 없어요.')
    return r['text']
