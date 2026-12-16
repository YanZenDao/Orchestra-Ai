import {env} from 'cloudflare:workers';
export const dynamic='force-dynamic';
const hex=(b:ArrayBuffer)=>Array.from(new Uint8Array(b)).map(v=>v.toString(16).padStart(2,'0')).join('');
const hash=async(s:string)=>hex(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)));
const json=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY'}});
export async function POST(request:Request){try{
 const e=env as unknown as {DB:D1Database;REVIEW_ADMIN_SECRET?:string};if(!e.DB)return json({error:'Хранилище не подключено'},503);
 if(Number(request.headers.get('content-length')||0)>500000)return json({error:'Превышен размер'},413);
 const raw=await request.text();if(raw.length>450000)return json({error:'Превышен размер'},413);const body=JSON.parse(raw);const path=new URL(request.url).pathname;
 if(path==='/api/admin'){
  if(!e.REVIEW_ADMIN_SECRET||request.headers.get('Authorization')!=='Bearer '+e.REVIEW_ADMIN_SECRET)return json({error:'Доступ закрыт'},403);
  const id=String(body.id||'');if(!/^[a-f0-9]{32}$/.test(id))return json({error:'Некорректный запрос'},400);
  if(body.action==='create'){
   if(!/^[a-f0-9]{64}$/.test(body.tokenHash)||!/^[a-f0-9]{64}$/.test(body.pinHash)||!/^[a-f0-9]{32}$/.test(body.salt)||!body.snapshot||!Array.isArray(body.snapshot.decisions)||body.snapshot.decisions.length<1||body.snapshot.decisions.length>30)return json({error:'Некорректный пакет'},400);
   if(body.expires<Date.now()+60000||body.expires>Date.now()+30*86400000)return json({error:'Некорректный срок'},400);
   const existing=await e.DB.prepare('SELECT token_hash,snapshot FROM reviews WHERE id=?').bind(id).first<{token_hash:string;snapshot:string}>();
   if(existing){if(existing.token_hash!==body.tokenHash||existing.snapshot!==JSON.stringify(body.snapshot))return json({error:'Конфликт пакета'},409);return json({id,created:true});}
   await e.DB.prepare('INSERT INTO reviews(id,token_hash,pin_hash,salt,snapshot,expires,created) VALUES(?,?,?,?,?,?,?)').bind(id,body.tokenHash,body.pinHash,body.salt,JSON.stringify(body.snapshot),body.expires,Date.now()).run();return json({id,created:true});
  }
  if(body.action==='revoke'){await e.DB.prepare('UPDATE reviews SET revoked=1 WHERE id=?').bind(id).run();return json({revoked:true});}
  if(body.action==='poll'){const record=await e.DB.prepare('SELECT response,revoked,expires FROM reviews WHERE id=?').bind(id).first();return record?json(record):json({error:'Не найдено'},404);}
  return json({error:'Операция недоступна'},400);
 }
 if(path!=='/api/review'||request.headers.get('Origin')!==new URL(request.url).origin)return json({error:'Доступ закрыт'},403);
 const id=String(body.id||''),token=(request.headers.get('Authorization')||'').replace(/^Review /,'');
 if(!/^[a-f0-9]{32}$/.test(id)||!/^[a-f0-9]{64}$/.test(token))return json({error:'Ссылка недействительна'},403);
 const record=await e.DB.prepare('SELECT * FROM reviews WHERE id=?').bind(id).first<Record<string,any>>();
 if(!record||record.revoked||record.expires<Date.now()||await hash(token)!==record.token_hash)return json({error:'Ссылка недействительна или отозвана'},403);
 if(record.attempts>=8)return json({error:'Попытки исчерпаны. Запросите новую ссылку у менеджера.'},429);
 if(!/^\d{6}$/.test(String(body.pin))||await hash(record.salt+body.pin)!==record.pin_hash){await e.DB.prepare('UPDATE reviews SET attempts=attempts+1 WHERE id=?').bind(id).run();return json({error:'Неверный код доступа'},403);}
 if(body.action==='view')return json({snapshot:JSON.parse(record.snapshot),response:record.response?JSON.parse(record.response):null,expires:record.expires});
 if(body.action==='approve'||body.action==='rework'){
  const name=String(body.name||'').trim(),comment=String(body.comment||'').trim();if(!name||name.length>150||comment.length>5000||body.action==='rework'&&!comment)return json({error:'Укажите имя и комментарий для доработки'},400);
  const response={action:body.action,name,comment,at:new Date().toISOString(),identity:'Имя указано получателем ссылки; вход подтверждён кодом доступа'};
  const result=await e.DB.prepare('UPDATE reviews SET response=? WHERE id=? AND response IS NULL AND revoked=0 AND expires>?').bind(JSON.stringify(response),id,Date.now()).run();
  if(!result.meta.changes)return json({error:'Ответ уже зафиксирован или ссылка недействительна'},409);return json({saved:true,response});
 }
 return json({error:'Операция недоступна'},400);
}catch{return json({error:'Запрос не выполнен'},400);}}
