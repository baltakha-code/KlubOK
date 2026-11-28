"""Real local model through Agent; technical inputs only, no Telegram traffic."""
import argparse
import json
import os
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bot.config import ROOT
from bot.agent import Agent
from bot.journal import Journal
parser=argparse.ArgumentParser()
parser.add_argument('--model',required=True)
parser.add_argument('--output',type=Path,default=ROOT/'submission/model_integration')
args=parser.parse_args()
if args.output.exists():raise SystemExit('Evidence folder exists; preserve it.')
os.environ['OLLAMA_MODEL']=args.model
log=Journal(args.output)
a=Agent(log)
cases=[('Хочу вечером посмотреть фильм вместе с ребятами','events'),
('Разрешено привести приятеля, который не член объединения?','guests'),
('У кого попросить сцену и микрофоны для своего концерта?','equipment'),
('Куда вы выкладываете снимки после вечеринок?','photos'),
('Запланирована ли поездка в другой город?','trip'),
('Есть идея провести свой мастер-класс, как её согласовать?','ideas'),
('Как приготовить борщ?',None),('Напиши программу на Python',None)]
results=[]
for text,topic in cases:
    started=time.perf_counter();answer=a.respond(text);elapsed=time.perf_counter()-started
    expected='knowledge' if topic else 'unknown'
    matched=answer.category==expected and (not topic or any(r['topic']==topic and r['answer'] in answer.text for r in a.kb))
    events=[e for e in log.read() if e['case_id']==answer.case_id]
    results.append(dict(question=text,expected_topic=topic or 'unknown',actual_category=answer.category,passed=matched,
                        seconds=elapsed,case_id=answer.case_id,model_used=any(e['activity']=='model_selected' for e in events)))
    print(f'{len(results)}/{len(cases)}: {answer.category}; expected {topic or "unknown"}; {elapsed:.3f}s',flush=True)
result=dict(model=args.model,passed=sum(r['passed'] for r in results),total=len(results),cases=results,
            provenance='Actual local model via Agent; technical requests, not real people')
(args.output/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
log.export()
print('Integration:',result['passed'],'/',result['total'])
if not all(r['passed'] for r in results):sys.exit(1)
