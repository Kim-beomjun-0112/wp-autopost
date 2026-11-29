#!/usr/bin/env python3
"""사용: python3 split_voice.py 입력.mp3 출력접두어 예상줄수  → 접두어_0.wav ... (1.12배속, 16k mono)"""
import os
import subprocess, re, sys
os.makedirs(os.path.dirname(os.path.abspath(sys.argv[2])), exist_ok=True)
src, prefix, n_expected = sys.argv[1], sys.argv[2], int(sys.argv[3])
tmp = prefix + "_fast.wav"
subprocess.run(["ffmpeg","-loglevel","error","-y","-i",src,"-filter:a","atempo=1.12","-ac","1","-ar","16000",tmp],check=True)
dur = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",tmp]))
for noise, d in [(-38,0.6),(-38,0.5),(-35,0.45),(-40,0.7)]:
    out = subprocess.run(["ffmpeg","-i",tmp,"-af",f"silencedetect=noise={noise}dB:d={d}","-f","null","-"],capture_output=True,text=True).stderr
    ss=[float(x) for x in re.findall(r"silence_start: ([\d.]+)",out)]; se=[float(x) for x in re.findall(r"silence_end: ([\d.]+)",out)]
    segs=[]; cur=0.0
    for s,e in zip(ss,se):
        if s-cur>0.15: segs.append((cur,s))
        cur=e
    if dur-cur>0.15: segs.append((cur,dur))
    if len(segs)==n_expected: break
print(noise,d,len(segs))
for i,(a,b) in enumerate(segs):
    a=max(0,a-0.08); b=min(dur,b+0.08)
    subprocess.run(["ffmpeg","-loglevel","error","-y","-i",tmp,"-ss",f"{a:.3f}","-to",f"{b:.3f}","-c:a","pcm_s16le",f"{prefix}_{i}.wav"],check=True)
    print(i, round(b-a,2))
