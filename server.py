import os, sqlite3, json, secrets, hashlib, hmac, time, re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parent
os.umask(0o077)
DB=ROOT/'private.sqlite3'
def db():
 c=sqlite3.connect(DB);c.row_factory=sqlite3.Row;return c
def password(p,s):return hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
with db() as c:
 c.executescript('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,salt TEXT,hash TEXT,role TEXT); CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,uid INTEGER,expires INTEGER); CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY,uid INTEGER,kind TEXT,data TEXT,created TEXT);')
 if os.getenv('ADMIN_EMAIL') and len(os.getenv('ADMIN_PASSWORD',''))>=10:
  salt=secrets.token_hex(16);c.execute('INSERT OR IGNORE INTO users(email,salt,hash,role) VALUES(?,?,?,?)',(os.environ['ADMIN_EMAIL'].lower(),salt,password(os.environ['ADMIN_PASSWORD'],salt),'admin'))
class Handler(BaseHTTPRequestHandler):
 def reply(self,status,data,cookie=None):
  self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');
  if cookie is not None:self.send_header('Set-Cookie',f'session={cookie}; HttpOnly; SameSite=Strict; Path=/'+('; Secure' if os.getenv('SECURE_COOKIE')=='1' else '')+('' if cookie else '; Max-Age=0'))
  self.end_headers();self.wfile.write(json.dumps(data,ensure_ascii=False).encode())
 def do_GET(self):self.handle_request()
 def do_POST(self):self.handle_request()
 def do_DELETE(self):self.handle_request()
 def do_PATCH(self):self.handle_request()
 def handle_request(self):
  try:self.route()
  except (ValueError,KeyError,TypeError):self.reply(400,{'error':'Data tidak valid.'})
  except sqlite3.IntegrityError:self.reply(409,{'error':'Email sudah terdaftar.'})
 def route(self):
  path=self.path.split('?')[0];method=self.command
  if not path.startswith('/api/'):
   files={'/':'index.html','/index.html':'index.html','/style.css':'style.css','/script.js':'script.js','/enhancement.js':'enhancement.js'}
   if method!='GET' or path not in files:return self.reply(404,{'error':'Not found'})
   f=ROOT/files[path];self.send_response(200);self.send_header('Content-Type',{'html':'text/html','css':'text/css','js':'application/javascript'}[f.suffix[1:]]+'; charset=utf-8');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(f.read_bytes());return
  if method!='GET' and self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host',''),'https://'+self.headers.get('Host','')):return self.reply(403,{'error':'Origin ditolak'})
  n=int(self.headers.get('Content-Length','0')); 
  if n>30000:return self.reply(413,{'error':'Data terlalu panjang'})
  d=json.loads(self.rfile.read(n)) if n else {}; token=next((x.strip()[8:] for x in self.headers.get('Cookie','').split(';') if x.strip().startswith('session=')),'')
  with db() as c:
   u=c.execute('SELECT users.* FROM users JOIN sessions ON users.id=sessions.uid WHERE token=? AND expires>?',(token,int(time.time()))).fetchone()
   if path in ('/api/login','/api/register') and method=='POST':
    email=d['email'].strip().lower();p=d['password'];
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not 10<=len(p)<=128 or len(email)>254:raise ValueError()
    if path.endswith('register'):
     salt=secrets.token_hex(16);c.execute('INSERT INTO users(email,salt,hash,role) VALUES(?,?,?,?)',(email,salt,password(p,salt),'user'))
    u=c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    if not u or not hmac.compare_digest(u['hash'],password(p,u['salt'])):return self.reply(401,{'error':'Email atau password salah.'})
    t=secrets.token_urlsafe(32);c.execute('INSERT INTO sessions VALUES(?,?,?)',(t,u['id'],int(time.time())+86400));return self.reply(200,{'role':u['role']},t)
   if path=='/api/logout' and method=='POST':c.execute('DELETE FROM sessions WHERE token=?',(token,));return self.reply(200,{},'')
   if not u:return self.reply(401,{'error':'Silakan masuk terlebih dahulu.'})
   if path=='/api/me':return self.reply(200,{'role':u['role']})
   parts=path.split('/');kind=parts[2];rid=int(parts[3]) if len(parts)==4 else None
   if kind not in ('mood','journal','counsel','admin'):return self.reply(404,{'error':'Not found'})
   admin=kind=='admin';
   if admin and u['role']!='admin':return self.reply(403,{'error':'Akses ditolak'})
   if method=='GET':
    rows=c.execute('SELECT * FROM records WHERE kind=? ORDER BY id DESC',('counsel',)) if admin else c.execute('SELECT * FROM records WHERE kind=? AND uid=? ORDER BY id DESC',(kind,u['id']));return self.reply(200,[dict(json.loads(r['data']),id=r['id'],created=r['created']) for r in rows])
   if admin and method=='PATCH':
    r=c.execute('SELECT * FROM records WHERE id=? AND kind="counsel"',(rid,)).fetchone();
    if not r or d['status'] not in ('Pending','Approved','Rejected'):raise ValueError()
    data=json.loads(r['data']);data['status']=d['status'];c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(data),rid));return self.reply(200,{})
   if method in ('DELETE','PATCH'):
    if kind!='journal' or not c.execute('SELECT id FROM records WHERE id=? AND uid=? AND kind=?',(rid,u['id'],kind)).fetchone():return self.reply(404,{'error':'Catatan tidak ditemukan'})
    if method=='DELETE':c.execute('DELETE FROM records WHERE id=?',(rid,));return self.reply(200,{})
   if method not in ('POST','PATCH') or admin:return self.reply(405,{'error':'Metode ditolak'})
   def field(k,maxlen,optional=False):
    v=d.get(k,'').strip();
    if len(v)>maxlen or (not v and not optional):raise ValueError()
    return v
   if kind=='journal':
    data={'title':field('title',150),'category':field('category',30),'body':field('body',10000),'mood':field('mood',30,True)}
    if data['category'] not in ('Daily Journal','Mood Reflection','Free Writing','My Reflection'):raise ValueError()
   elif kind=='mood':
    data={'mood':field('mood',20),'note':field('note',3000,True),'need':field('need',30)}
    if data['mood'] not in ('Happy','Calm','Sad','Anxious','Tired','Confused') or data['need'] not in ('To Be Heard','Some Rest','Encouragement','Guidance'):raise ValueError()
   else:
    data={k:field(k,m,k=='story') for k,m in [('name',120),('age',3),('phone',20),('topic',150),('story',3000),('method',20),('date',10),('time',5)]}
    if not 18<=int(data['age'])<=120 or not re.fullmatch(r'[+0-9 ()-]{8,20}',data['phone']) or data['method'] not in ('Online','Tatap muka') or d.get('consent')!='on' or datetime.fromisoformat(data['date']+'T'+data['time']).replace(tzinfo=ZoneInfo('Asia/Jakarta'))<=datetime.now(ZoneInfo('Asia/Jakarta')):raise ValueError()
    data['status']='Pending'
   if method=='PATCH':c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(data),rid))
   else:c.execute('INSERT INTO records(uid,kind,data,created) VALUES(?,?,?,?)',(u['id'],kind,json.dumps(data),datetime.now(ZoneInfo('Asia/Jakarta')).isoformat()))
   return self.reply(200,{})
if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',int(os.getenv('PORT','8000'))),Handler).serve_forever()
