import os,sys,tempfile,unittest,json,time,threading,urllib.request,urllib.error,io,zipfile,base64
from pathlib import Path
from unittest.mock import patch
TMP=tempfile.TemporaryDirectory();os.environ['STUDY_DATA_DIR']=TMP.name
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from pypdf import PdfWriter
from providers import ProviderError,validate_base,json_reply

LESSON={'page':1,'title':'연습 해설','lead':'원문과 해설 구분','sections':[['개념','설명']],'diagram':['그림 읽기'],'review':[],'quiz':{'q':'질문','a':'답'},'caution':''}
class Workflow(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
  cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start();cls.base=f'http://127.0.0.1:{cls.http.server_port}'
 @classmethod
 def tearDownClass(cls):cls.http.shutdown();cls.http.server_close()
 def request(self,path,data=None,token=True,origin=None):
  headers={}
  if data is not None:headers={'Content-Type':'application/json','X-Study-Token':server.TOKEN if token else 'invalid'}
  if origin:headers['Origin']=origin
  r=urllib.request.Request(self.base+path,data=json.dumps(data).encode() if data is not None else None,headers=headers)
  with urllib.request.urlopen(r) as response:return json.load(response)
 def wait(self,jid):
  end=time.time()+30
  while server.JOBS[jid]['status']=='running' and time.time()<end:time.sleep(.05)
  return server.JOBS[jid]
 def project(self):
  w=PdfWriter();w.add_blank_page(width=200,height=200);b=io.BytesIO();w.write(b)
  r=self.request('/api/import',{'title':'검증용 자료','data':base64.b64encode(b.getvalue()).decode(),'auto':False})
  self.assertEqual(self.wait(r['job'])['status'],'done');return r['project']
 def test_import_generate_evidence_export(self):
  pid=self.project()
  self.assertEqual(len(self.request('/api/project/'+pid)['pages']),1)
  with patch.object(server,'chat',return_value=LESSON):
   server.CONFIG['model']='test-model'
   r=self.request('/api/generate',{'project':pid,'page':1});self.assertEqual(self.wait(r['job'])['status'],'done')
  seg=self.request('/api/transcript',{'project':pid,'page':1,'text':'이 부분은 시험에 중요합니다.','start':62})['segment']
  result={'items':[{'page':1,'kind':'explicit','text':'시험 강조','evidence':'시험에 중요합니다.','reason':'직접 강조'},{'page':1,'kind':'explicit','text':'거짓 근거','evidence':'교수가 하지 않은 말','reason':'추측'}]}
  with patch.object(server,'chat',return_value=result):
   r=self.request('/api/analyze',{'project':pid,'segment':seg['id']});self.assertEqual(self.wait(r['job'])['status'],'done')
  p=self.request('/api/project/'+pid);self.assertEqual(len(p['supplements']),1);self.assertFalse(p['supplements'][0]['approved'])
  self.request('/api/approve',{'project':pid,'id':p['supplements'][0]['id'],'approved':True})
  server.update(pid,lambda p:p.update(title='</script><script>alert(1)</script>'))
  z=zipfile.ZipFile(io.BytesIO(server.export_zip(pid)))
  self.assertIn('index.html',z.namelist());self.assertIn('source.pdf',z.namelist())
  self.assertNotIn('</script><script>alert(1)',z.read('index.html').decode())
  self.assertFalse(any(n.startswith('audio/') for n in z.namelist()))
 def test_audio_survives_provider_failure(self):
  pid=self.project()
  with patch.object(server,'transcribe',side_effect=ProviderError('연결 실패')):
   r=self.request('/api/audio',{'project':pid,'page':1,'filename':'test.webm','data':base64.b64encode(b'test-audio-fixture').decode(),'transcribe':True})
   self.assertEqual(self.wait(r['job'])['status'],'error')
  self.assertEqual((server.directory(pid)/'audio'/r['file']).read_bytes(),b'test-audio-fixture')
  self.assertEqual(len(server.load(pid)['recordings']),1)
 def test_secrets_and_origin(self):
  self.request('/api/config',{'key':'test-secret-123','model':'test','base_url':'https://api.openai.com/v1'})
  self.assertNotIn('test-secret-123',json.dumps(self.request('/api/state')))
  self.assertNotIn('test-secret-123',server.CFG_PATH.read_text())
  with self.assertRaises(urllib.error.HTTPError):self.request('/api/config',{},False)
  with self.assertRaises(urllib.error.HTTPError):self.request('/api/config',{},origin='https://unrelated.example')
  self.request('/api/config',{'base_url':'https://example.org/v1'})
  self.assertEqual(server.CONFIG['key'],'')
 def test_schema_and_paths(self):
  self.assertEqual(server.validate_lesson(LESSON,1,'original')['original'],'original')
  with self.assertRaises(ValueError):server.validate_lesson({**LESSON,'review':[2]},1,'')
  with self.assertRaises(ValueError):server.directory('../outside')
  with self.assertRaises(ValueError):validate_base('http://example.org/v1')
  self.assertEqual(json_reply('```json\n{"a":1}\n```'),{'a':1})
if __name__=='__main__':unittest.main()
