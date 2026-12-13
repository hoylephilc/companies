import json, subprocess, soundfile as sf, sys
from kokoro_onnx import Kokoro
k=Kokoro("/home/user/tts/kokoro-v1.0.onnx","/home/user/tts/voices-v1.0.bin")
d=json.load(open(sys.argv[1])); out=sys.argv[2]; tot=0
for x in d:
    s,sr=k.create(x['text'],voice="am_michael",speed=1.0,lang="en-us")
    w=f"/tmp/{x['id']}.wav"; sf.write(w,s,sr); dur=len(s)/sr; tot+=dur; x['dur']=round(dur)
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",w,"-ac","1","-b:a","64k",f"{out}/{x['n']}-{x['id']}.mp3"],check=True)
    print(x['id'],round(dur))
json.dump(d,open(sys.argv[1],'w'),indent=1); print("total",round(tot/60,1))
