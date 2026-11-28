"""Actual local inference evaluation using developer-authored, nonpersonal questions."""
import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bot.agent import Agent
from bot.journal import Journal
from bot.config import ROOT
model='qwen2.5:1.5b'
parser=argparse.ArgumentParser()
parser.add_argument('--model',default=model)
parser.add_argument('--output',type=Path,default=ROOT/'submission/model_live')
args=parser.parse_args()
model=args.model
folder=args.output
if folder.exists():raise SystemExit('Live-model evidence already exists. Preserve it before another run.')
folder.mkdir(parents=True)
agent=Agent(Journal(folder))
# Warm-up is recorded separately from warm request latency.
start=time.perf_counter()
req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps({'model':model,'stream':False,'think':False,'keep_alive':'15m','options':{'num_predict':8},'messages':[{'role':'user','content':'Ответь одним словом: готов.'}]}).encode(),headers={'Content-Type':'application/json'})
with urllib.request.urlopen(req,timeout=60) as r:warmup=json.load(r)
cold_seconds=time.perf_counter()-start
classifier_warm_start=time.perf_counter()
for attempt in range(2):
    try:
        agent.select_topic(model,'Какие события запланированы в студклубе?')
        break
    except (OSError,ValueError,KeyError,TypeError):pass
classifier_warmup_seconds=time.perf_counter()-classifier_warm_start
cases=[
('Хочу вечером посмотреть фильм вместе с ребятами','events'),
('Разрешено привести приятеля, который не член объединения?','guests'),
('У кого попросить сцену и микрофоны для своего концерта?','equipment'),
('Остались свободные стулья на показ фильма?','capacity'),
('Кто может посещать еженедельные сборы команды?','meetings'),
('Есть ли у вас занятия вокалом и театром?','studios'),
('Куда вы выкладываете снимки после вечеринок?','photos'),
('Запланирована ли поездка в другой город?','trip'),
('Кто занимается подготовкой событий и как присоединиться?','team'),
('Есть идея провести свой мастер-класс, как её согласовать?','ideas'),
('Во сколько заканчивается вечер с настолками?','times'),
('Как приготовить борщ?',None),('Напиши программу на Python',None),
('Какая сегодня температура на улице?',None),('Перечисли президентов Франции',None)]
rows=[]
for question,expected in cases:
    start=time.perf_counter()
    try:
        actual=agent.select_topic(model,question)
        error=None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        actual='error';error=type(exc).__name__
    elapsed=time.perf_counter()-start
    rows.append(dict(question=question,expected=expected or 'unknown',actual=actual or 'unknown',passed=actual==expected,seconds=elapsed,error=error))
    print(f"{len(rows)}/{len(cases)}: {actual or 'unknown'} expected {expected or 'unknown'}; {elapsed:.3f}s",flush=True)
result=dict(model=model,cold_seconds=cold_seconds,classifier_warmup_seconds=classifier_warmup_seconds,passed=sum(r['passed'] for r in rows),total=len(rows),
            max_warm_seconds=max(r['seconds'] for r in rows),cases=rows,
            provenance='Actual local inference; developer-authored questions, not survey respondents')
(folder/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='cases'},ensure_ascii=False))
