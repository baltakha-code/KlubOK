"""Project-local portable Ollama from its official release; no PATH or registry edits."""
import io
import os
import subprocess
import urllib.request
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
URL='https://github.com/ollama/ollama/releases/download/v0.40.19/ollama-windows-amd64.zip'
TARGET=ROOT/'.tools/ollama'
class RemoteZip(io.RawIOBase):
    def __init__(self,url):
        with urllib.request.urlopen(urllib.request.Request(url,method='HEAD'),timeout=30) as r:
            self.size=int(r.headers['Content-Length']); self.url=r.url
        self.pos=0;self.cache={};self.block=2*1024*1024
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,n,whence=0):
        self.pos=n if whence==0 else self.pos+n if whence==1 else self.size+n
        return self.pos
    def read(self,n=-1):
        n=min(n if n>=0 else self.size-self.pos,self.size-self.pos)
        chunks=[]
        while n>0:
            block=self.pos//self.block;offset=self.pos%self.block
            if block not in self.cache:
                start=block*self.block;end=min(self.size-1,start+self.block-1)
                req=urllib.request.Request(self.url,headers={'Range':f'bytes={start}-{end}'})
                with urllib.request.urlopen(req,timeout=60) as r:
                    if r.status!=206:raise RuntimeError('HTTP range not supported')
                    self.cache[block]=r.read()
            data=self.cache[block][offset:offset+n]
            if not data:break
            chunks.append(data);self.pos+=len(data);n-=len(data)
        return b''.join(chunks)
TARGET.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(RemoteZip(URL)) as archive:
    selected=[i for i in archive.infolist() if not i.is_dir() and '/cuda_' not in i.filename]
    for info in selected:
        target=(TARGET/info.filename).resolve()
        if not target.is_relative_to(TARGET.resolve()):raise RuntimeError('Unsafe ZIP member')
        if target.exists() and target.stat().st_size==info.file_size:continue
        target.parent.mkdir(parents=True,exist_ok=True)
        content=archive.read(info) # zipfile checks CRC
        target.write_bytes(content)
    print(f'Installed {len(selected)} official CLI/CPU/Vulkan files locally.',flush=True)
