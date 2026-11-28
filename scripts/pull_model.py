import argparse
import json
import urllib.request
parser=argparse.ArgumentParser()
parser.add_argument('--model',default='qwen2.5:1.5b')
args=parser.parse_args()
req=urllib.request.Request('http://127.0.0.1:11434/api/pull',data=json.dumps({'model':args.model,'stream':True}).encode(),headers={'Content-Type':'application/json'})
last=-1
with urllib.request.urlopen(req,timeout=60) as result:
    for line in result:
        event=json.loads(line)
        if 'error' in event:raise SystemExit(event['error'])
        if event.get('total'):
            percent=int(100*event.get('completed',0)/event['total'])
            if percent//10!=last:
                print(event.get('status'),percent,'%',flush=True);last=percent//10
        else:print(event.get('status'),flush=True)
