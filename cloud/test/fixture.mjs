import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import worker,{BotState} from '../src/worker.mjs';

const SECRET='test-webhook-secret-'.repeat(3),MIGRATE='test-admin-secret-'.repeat(3);
export function fixture() {
  const db=new DatabaseSync(':memory:');
  const sql={exec(query,...args) {
    if (query.trim().startsWith('CREATE TABLE')) {db.exec(query);return {toArray:()=>[]};}
    const statement=db.prepare(query);
    const rows=statement.columns().length?statement.all(...args):(statement.run(...args),[]);
    return {toArray:()=>rows,one:()=>{assert.equal(rows.length,1);return rows[0];},[Symbol.iterator]:()=>rows[Symbol.iterator]()};
  }};
  let gate=Promise.resolve();
  const ctx={storage:{sql,transactionSync(fn){db.exec('BEGIN');try {const result=fn();db.exec('COMMIT');return result;}catch(e){db.exec('ROLLBACK');throw e;}}},blockConcurrencyWhile(fn){const next=gate.then(fn);gate=next.catch(()=>{});return next;}};
  const env={TELEGRAM_BOT_TOKEN:'test-only-not-a-real-token',WEBHOOK_SECRET:SECRET,MIGRATION_SECRET:MIGRATE,ADMIN_CHAT_ID:'999',AI:{run:async()=>({choices:[{message:{content:'{"topic":"unknown"}'}}]})}};
  const actor=new BotState(ctx,env);
  env.BOT_STATE={idFromName:()=>1,get:()=>actor};
  const sent=[];
  actor.api=async(method,payload)=>{sent.push({method,...payload});return {message_id:sent.length};};
  return {db,env,actor,sent,request:(path,body,admin=false)=>worker.fetch(new Request('https://example.test'+path,{method:body===undefined?'GET':'POST',headers:admin?{Authorization:'Bearer '+MIGRATE}:{'X-Telegram-Bot-Api-Secret-Token':SECRET},body:body===undefined?undefined:JSON.stringify(body)}),env)};
}
export const update=(id,text,chat=123)=>({update_id:id,message:{text,chat:{id:chat,type:'private'}}});
