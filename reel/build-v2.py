import subprocess
R="/tmp/claude-0/s/287340686435/scratchpad/tapiales/rot/"
W,H=1080,1920
clips=[("_DSC1709",0.5,1.5),("_DSC1709",5.5,1.4),("_DSC1635",3.5,1.5),("_DSC1759",3.0,1.4),
       ("_DSC1650",5.0,1.5),("_DSC1709",8.5,1.4),("_DSC1774",1.0,1.4),("_DSC1635",6.5,1.4)]
END=1.5
inp=[];fc=[]
for i,(n,s,d) in enumerate(clips):
    inp+=["-ss",str(s),"-t",str(d),"-i",R+n+".mp4"]
    fc.append(f"[{i}:v]setpts=PTS-STARTPTS,fps=30,scale={W}:{H},setsar=1,format=yuv420p[v{i}]")
k=len(clips)
inp+=["-loop","1","-t",str(END),"-i","end.png"]
fc.append(f"[{k}:v]fps=30,scale={W}:{H},setsar=1,format=yuv420p[v{k}]")
fc.append("".join(f"[v{i}]" for i in range(k+1))+f"concat=n={k+1}:v=1:a=0[out]")
subprocess.run(["ffmpeg","-v","error","-y"]+inp+["-filter_complex",";".join(fc),"-map","[out]","-c:v","libx264","-crf","17","-preset","medium","-pix_fmt","yuv420p","-movflags","+faststart","reel2.mp4"],check=True)
