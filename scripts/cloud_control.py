"""Cloud deployment checks and guarded polling-to-webhook migration. Never prints secrets."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time
import urllib.request
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from bot.config import load_env
from bot.journal import Journal, GENESIS, event_hash
from bot.process_lock import ProcessLock, AlreadyRunning
from bot.telegram import Telegram


def validate(data):
    previous=GENESIS
    for event in data['events']:
        if event.get('prev_hash')!=previous or event.get('hash')!=event_hash(event):
            raise ValueError('Cloud journal integrity check failed')
        previous=event['hash']
    if data['checkpoint']!={'count':len(data['events']),'hash':previous}:
        raise ValueError('Cloud checkpoint mismatch')
    return data


def pause_local(enabled):
    (ROOT/'runtime/service_control.json').write_text(json.dumps({'enabled':enabled}),encoding='utf-8')


def wait_paused():
    for _ in range(25):
        state=json.loads((ROOT/'runtime/service_status.json').read_text(encoding='utf-8'))
        if state.get('state')=='paused':
            try:
                with ProcessLock(ROOT/'runtime/bot.lock'):return
            except AlreadyRunning:pass
        time.sleep(1)
    raise RuntimeError('Local polling has not stopped; webhook was not changed')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['health','status','model-test','export','cutover','rollback'])
    parser.add_argument('--retries',type=int,default=1)
    args=parser.parse_args()
    config=json.loads((ROOT/'.cloudflare.env').read_text(encoding='utf-8'))
    base=config['PUBLIC_URL'].rstrip('/')
    if not base.startswith('https://') or not base.endswith('.workers.dev'):
        raise ValueError('Unexpected Cloudflare endpoint')
    def remote(path,body=None,private=True):
        headers={'content-type':'application/json','User-Agent':'KlubOK-Deploy/1.0 (+https://t.me/KlubOK_Study_281126_bot)'}
        if private:headers['Authorization']='Bearer '+config['MIGRATION_SECRET']
        request=urllib.request.Request(base+path,data=None if body is None else json.dumps(body,ensure_ascii=False).encode(),headers=headers)
        with urllib.request.urlopen(request,timeout=35) as response:return json.load(response)
    if args.action=='health':
        for attempt in range(max(1,min(args.retries,60))):
            try:
                print(json.dumps(remote('/health',private=False)));return
            except OSError as error:
                print(f'Health attempt {attempt+1}: {type(error).__name__}',flush=True)
                if attempt+1>=args.retries:raise SystemExit(1) from None
                time.sleep(5)
    if args.action=='status':print(json.dumps(remote('/admin/status'),ensure_ascii=True));return
    if args.action=='model-test':
        print(json.dumps(remote('/admin/model-test',{'texts':['У кого попросить сцену и микрофоны для своего концерта?','Куда вы выкладываете снимки после вечеринок?','Как приготовить борщ?']}),ensure_ascii=True));return
    if args.action=='export':
        data=validate(remote('/admin/export'))
        folder=ROOT/'runtime/cloud_exports';folder.mkdir(exist_ok=True)
        filename=folder/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json')
        filename.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Cloud export verified:',data['checkpoint']['count'],'events');return
    load_env();telegram=Telegram(os.environ['TELEGRAM_BOT_TOKEN'])
    if args.action=='rollback':
        current=telegram.call('getWebhookInfo')
        if current.get('url') and current['url']!=base+'/telegram':raise RuntimeError('A different webhook is configured; rollback aborted')
        telegram.call('deleteWebhook',drop_pending_updates=False)
        pause_local(True)
        print('Webhook removed; local supervisor enabled. Cloud journal was preserved.');return
    if not remote('/health',private=False).get('configured'):raise RuntimeError('Cloud secrets are not ready')
    cloud=validate(remote('/admin/export'))
    existing=telegram.call('getWebhookInfo').get('url','')
    if existing==base+'/telegram':
        pause_local(False);print('Webhook already points to this cloud deployment.');return
    if existing:raise RuntimeError('A different webhook is configured; migration aborted')
    changed=False
    try:
        pause_local(False);wait_paused()
        journal=Journal(ROOT/'runtime');events=journal.read()
        checkpoint={'count':len(events),'hash':events[-1]['hash'] if events else GENESIS}
        backup=ROOT/'runtime'/('before_cloud_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
        backup.mkdir()
        for name in ['events.jsonl','checkpoint.json','offset.txt']:
            source=ROOT/'runtime'/name
            if source.exists():shutil.copy2(source,backup/name)
        if cloud['checkpoint']['count']==0:
            remote('/admin/import',{'events':events,'checkpoint':checkpoint})
        elif cloud['checkpoint']!=checkpoint:raise RuntimeError('Cloud and local journals differ; no overwrite performed')
        imported=validate(remote('/admin/export'))
        if imported['checkpoint']!=checkpoint:raise RuntimeError('Imported journal does not match local checkpoint')
        telegram.call('setWebhook',url=base+'/telegram',secret_token=config['WEBHOOK_SECRET'],max_connections=1,allowed_updates=['message'],drop_pending_updates=False)
        changed=True
        result=telegram.call('getWebhookInfo')
        if result.get('url')!=base+'/telegram':raise RuntimeError('Telegram webhook verification failed')
        proof={'date':datetime.now(timezone.utc).isoformat(),'worker_url':base,'migrated_events':checkpoint['count'],'migration_hash':checkpoint['hash'],'webhook_configured':True,'local_polling_paused':True,'pending_updates':result.get('pending_update_count',0),'plan':'Cloudflare Free; no payment method or paid plan configured'}
        (ROOT/'submission/cloud_deployment.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(proof))
    except Exception:
        # A timed-out setWebhook may have succeeded remotely; verify before re-enabling polling.
        try:
            actual_url=telegram.call('getWebhookInfo').get('url','')
            if actual_url==base+'/telegram':telegram.call('deleteWebhook',drop_pending_updates=False)
            elif actual_url:raise RuntimeError('Unexpected webhook during rollback')
            pause_local(True)
        except Exception:
            print('Telegram mode could not be verified; local polling remains paused to avoid a conflict.')
        raise


if __name__=='__main__':
    try:main()
    except Exception as error:
        # A URL can contain a Telegram credential. Avoid printing exception URLs/tracebacks.
        print('Operation failed:',type(error).__name__,'; local data was not deleted.')
        sys.exit(1)
