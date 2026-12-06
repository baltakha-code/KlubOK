import {KB, GENESIS, sha256, eventHash, verifyEvents, prepare, modelTopic, HELP} from './core.mjs';

const json = (body, status = 200) => Response.json(body, {status, headers: {'cache-control':'no-store'}});
export function secretEquals(actual, expected) {
  if (typeof expected !== 'string' || expected.length < 24 || typeof actual !== 'string') return false;
  let diff = actual.length ^ expected.length;
  for (let i=0; i<expected.length; i++) diff |= (actual.charCodeAt(i) || 0) ^ expected.charCodeAt(i);
  return diff === 0;
}
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/health' && request.method === 'GET') return json({ok:true, version:'cloud-v1', knowledge:KB.length, configured:Boolean(env.TELEGRAM_BOT_TOKEN && env.WEBHOOK_SECRET && env.MIGRATION_SECRET), storage:'durable-sqlite'});
    const webhook = url.pathname === '/telegram' && request.method === 'POST';
    const admin = url.pathname.startsWith('/admin/');
    if (!webhook && !admin) return json({error:'Not found'},404);
    if (webhook && !secretEquals(request.headers.get('X-Telegram-Bot-Api-Secret-Token'),env.WEBHOOK_SECRET)) return json({error:'Unauthorized'},401);
    if (admin && !secretEquals(request.headers.get('Authorization'), 'Bearer '+(env.MIGRATION_SECRET || ''))) return json({error:'Unauthorized'},401);
    if (!env.TELEGRAM_BOT_TOKEN || !env.WEBHOOK_SECRET || !env.MIGRATION_SECRET) return json({error:'Configuration pending'},503);
    if (Number(request.headers.get('content-length') || 0) > 1024*1024) return json({error:'Too large'},413);
    return env.BOT_STATE.get(env.BOT_STATE.idFromName('main')).fetch(request);
  }
};

export class BotState {
  constructor(ctx, env) {
    this.ctx=ctx;this.env=env;this.sql=ctx.storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, payload TEXT NOT NULL, case_id TEXT NOT NULL, category TEXT NOT NULL, activity TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS events_case ON events(case_id);
      CREATE INDEX IF NOT EXISTS events_activity ON events(activity);
      CREATE TABLE IF NOT EXISTS head(id INTEGER PRIMARY KEY CHECK(id=1), count INTEGER NOT NULL, hash TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS updates(key TEXT PRIMARY KEY, prepared TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);`);
    this.sql.exec('INSERT OR IGNORE INTO head VALUES(1,0,?)',GENESIS);
  }
  head() {const row=this.sql.exec('SELECT count,hash FROM head WHERE id=1').one(); return {count:Number(row.count),hash:row.hash};}
  events() {return this.sql.exec('SELECT payload FROM events ORDER BY seq LIMIT 10001').toArray().map(r=>JSON.parse(r.payload));}
  async append(caseId,category,activity,meta={},occurredAt) {
    const previous=this.head();
    const event={event_id:crypto.randomUUID().replaceAll('-',''),case_id:caseId,timestamp:occurredAt || new Date().toISOString(),category,activity,...meta,prev_hash:previous.hash};
    event.hash=await eventHash(event);
    this.ctx.storage.transactionSync(()=>{
      this.sql.exec('INSERT INTO events VALUES(?,?,?,?,?)',previous.count+1,JSON.stringify(event),caseId,category,activity);
      this.sql.exec('UPDATE head SET count=?,hash=? WHERE id=1',previous.count+1,event.hash);
    });
    return event;
  }
  pending() {
    return this.sql.exec("SELECT payload FROM events AS q WHERE activity='queued' AND NOT EXISTS(SELECT 1 FROM events AS r WHERE r.case_id=q.case_id AND r.activity='resolved') ORDER BY seq DESC LIMIT 20").toArray().map(r=>JSON.parse(r.payload));
  }
  async resolve(caseId) {
    const row=this.sql.exec("SELECT category FROM events WHERE case_id=? AND activity='queued' AND NOT EXISTS(SELECT 1 FROM events WHERE case_id=? AND activity='resolved') LIMIT 1",caseId,caseId).toArray()[0];
    if (!row) return false;
    await this.append(caseId,row.category,'resolved');return true;
  }
  report() {
    const categories=this.sql.exec("SELECT category,COUNT(*) AS n FROM events WHERE activity='received' GROUP BY category").toArray();
    const actions=Object.fromEntries(this.sql.exec('SELECT activity,COUNT(*) AS n FROM events GROUP BY activity').toArray().map(r=>[r.activity,Number(r.n)]));
    const pending=this.sql.exec("SELECT COUNT(*) AS n FROM events AS q WHERE activity='queued' AND NOT EXISTS(SELECT 1 FROM events AS r WHERE r.case_id=q.case_id AND r.activity='resolved')").one().n;
    return 'Обращений: '+(actions.received||0)+'\n'+categories.map(r=>`${r.category}: ${r.n}`).join('\n')+`\nОткрытых обращений: ${pending}\nЗакрыто: ${actions.resolved||0}\nОтветов через нейросеть: ${actions.model_selected||0}\nСбоев модели: ${actions.model_unavailable||0}`;
  }
  async api(method,payload) {
    const response=await fetch('https://api.telegram.org/bot'+this.env.TELEGRAM_BOT_TOKEN+'/'+method, {method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(6000)});
    let data;
    try {data=await response.json();} catch {throw new Error('Telegram response unavailable');}
    if (!response.ok || !data.ok) {const error=new Error('Telegram request failed');error.code=Number(data.error_code||response.status);throw error;}
    return data.result;
  }
  send(chatId,text) {return this.api('sendMessage',{chat_id:chatId,text:Array.from(text).slice(0,4000).join(''),reply_markup:{keyboard:[[{text:'Афиша'},{text:'Подать заявку'}],[{text:'/human'},{text:'/help'}]],resize_keyboard:true}});}
  fetch(request) {return this.ctx.blockConcurrencyWhile(()=>this.handle(request));}
  async handle(request) {
    const url=new URL(request.url);
    try {
      if (url.pathname==='/admin/status' && request.method==='GET') return json({ok:true,checkpoint:this.head(),report:this.report()});
      if (url.pathname==='/admin/model-test' && request.method==='POST') {
        const body=await request.json();
        if (!Array.isArray(body.texts) || body.texts.length>5 || body.texts.some(t=>typeof t!=='string' || t.length>500)) return json({error:'Invalid test set'},400);
        const results=[];
        for (const text of body.texts) {
          const started=Date.now();
          try {results.push({topic:await modelTopic(this.env,text),milliseconds:Date.now()-started});}
          catch {results.push({error:'AI unavailable',milliseconds:Date.now()-started});}
        }
        return json({model:this.env.AI_MODEL,results});
      }
      if (url.pathname==='/admin/export' && request.method==='GET') {
        const events=this.events();
        if (events.length>10000) return json({error:'Export exceeds batch limit'},413);
        const checkpoint=await verifyEvents(events,this.head());
        return json({events,checkpoint});
      }
      if (url.pathname==='/admin/import' && request.method==='POST') {
        if (this.head().count || this.sql.exec('SELECT key FROM settings WHERE key=?','imported').toArray().length) return json({error:'Journal already initialized'},409);
        const body=await request.json();
        if (!Array.isArray(body.events) || body.events.length>10000) return json({error:'Invalid migration'},400);
        const checkpoint=await verifyEvents(body.events,body.checkpoint);
        const allowed=new Set(['event_id','case_id','timestamp','category','activity','reason','prev_hash','hash','provenance','topic']);
        if (body.events.some(e=>Object.keys(e).some(k=>!allowed.has(k)))) return json({error:'Unexpected metadata fields'},400);
        this.ctx.storage.transactionSync(()=>{
          body.events.forEach((e,i)=>this.sql.exec('INSERT INTO events VALUES(?,?,?,?,?)',i+1,JSON.stringify(e),e.case_id,e.category,e.activity));
          this.sql.exec('UPDATE head SET count=?,hash=? WHERE id=1',checkpoint.count,checkpoint.hash);
          this.sql.exec('INSERT INTO settings VALUES(?,?)','imported',new Date().toISOString());
        });
        return json({ok:true,...checkpoint});
      }
      if (url.pathname!=='/telegram' || request.method!=='POST') return json({error:'Not found'},404);
      const source=await request.text();
      if (new TextEncoder().encode(source).length>32768) return json({error:'Too large'},413);
      let update;
      try {update=JSON.parse(source);} catch {return json({error:'Invalid JSON'},400);}
      if (!Number.isSafeInteger(update.update_id)) return json({error:'Invalid update'},400);
      const message=update.message;
      if (!message || message.chat?.type!=='private') return json({ok:true});
      if (typeof message.chat.id!=='number' || !Number.isSafeInteger(message.chat.id)) return json({error:'Invalid chat'},400);
      const key=await sha256(this.env.WEBHOOK_SECRET+':'+update.update_id);
      let record=this.sql.exec('SELECT prepared,done FROM updates WHERE key=?',key).toArray()[0];
      if (record?.done) return json({ok:true,duplicate:true});
      let answer;
      if (record) answer=JSON.parse(record.prepared);
      else {
        const text=typeof message.text==='string'?message.text:'';
        const parts=text.trim().split(/\s+/,2),command=(parts[0]||'').split('@')[0];
        if (command==='/start' || command==='/help') answer={reply:HELP};
        else if (['/report','/queue','/resolve','/verify'].includes(command)) {
          if (!this.env.ADMIN_CHAT_ID || String(message.chat.id)!==String(this.env.ADMIN_CHAT_ID)) answer={reply:'Эта команда доступна только администратору.'};
          else if (command==='/report') answer={reply:this.report()};
          else if (command==='/queue') answer={reply:this.pending().map(e=>`№${e.case_id} · ${e.category} · ${e.reason||''}`).join('\n') || 'Очередь пуста.'};
          else if (command==='/resolve') answer={reply:parts[1] ? (await this.resolve(parts[1])?'Обращение закрыто.':'Открытое обращение с таким номером не найдено.'):'Укажите номер: /resolve НОМЕР'};
          else {
            const result=await verifyEvents(this.events(),this.head());
            answer={reply:`Цепочка корректна: ${result.count} событий. Контрольный хэш: ${result.hash}`};
          }
        } else answer=await prepare(text,this,this.env);
        // Only a canned/KB answer is persisted. Never chat IDs or incoming user text.
        this.sql.exec('INSERT INTO updates VALUES(?,?,0,?)',key,JSON.stringify(answer),new Date().toISOString());
      }
      try {
        await this.send(message.chat.id,answer.reply);
        if (answer.caseId) await this.append(answer.caseId,answer.category,'sent');
      } catch (error) {
        if (answer.caseId) await this.append(answer.caseId,answer.category,'send_failed',{reason:String(error.code||'network')});
        if ([400,403].includes(error.code)) {this.sql.exec('UPDATE updates SET done=1 WHERE key=?',key);return json({ok:true});}
        return json({error:'Delivery temporarily unavailable'},503);
      }
      // Mark completed before optional admin notification to avoid resending the main reply.
      this.sql.exec('UPDATE updates SET done=1 WHERE key=?',key);
      if (answer.queued && this.env.ADMIN_CHAT_ID) {
        try {
          if (String(message.chat.id)!==String(this.env.ADMIN_CHAT_ID)) await this.send(this.env.ADMIN_CHAT_ID,`Учебное обращение №${answer.caseId} · ${answer.category}. Текст и контакты не передаются. /queue; /resolve ${answer.caseId}`);
          await this.append(answer.caseId,answer.category,'human_notified');
        } catch {await this.append(answer.caseId,answer.category,'notify_failed',{reason:'delivery'});}
      }
      return json({ok:true});
    } catch {return json({error:'Processing temporarily unavailable'},503);}
  }
}
