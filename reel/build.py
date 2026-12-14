import subprocess, os
from PIL import Image, ImageDraw
R="/tmp/claude-0/s/287340686435/scratchpad/tapiales/rot/"
W,H=1080,1920
FB="/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FM="/usr/share/fonts/opentype/inter/Inter-Medium.otf"
# gradient overlay (dark top+bottom for legibility)
g=Image.new("RGBA",(W,H),(0,0,0,0)); px=g.load()
for y in range(H):
    a=0
    if y>H*0.45: a=max(a,int(150*((y-H*0.45)/(H*0.55))**1.3))
    if y<H*0.25: a=max(a,int(110*(1-y/(H*0.25))**1.3))
    for x in range(W): px[x,y]=(20,12,18,a)
g.save("grad.png")
# end card
c=Image.new("RGB",(W,H),(246,235,216))
lg=Image.open("/home/user/paginaweb/public/brand/logo.png").convert("RGBA")
lg=lg.resize((480,int(480*lg.height/lg.width)),Image.LANCZOS)
c.paste(lg,((W-lg.width)//2,640),lg); c.save("end.png")

clips=[("_DSC1709",0.2,3.0),("_DSC1709",5.0,3.0),("_DSC1635",3.0,3.0),("_DSC1759",2.0,2.8),("_DSC1650",4.5,2.5),("_DSC1709",8.2,2.0)]
X=0.25; END=2.6
inputs=[]; fc=[]
for i,(n,s,d) in enumerate(clips):
    inputs+=["-ss",str(s),"-t",str(d+X),"-i",R+n+".mp4"]
    fc.append(f"[{i}:v]setpts=PTS-STARTPTS,fps=30,scale={W}:{H},setsar=1,format=yuv420p[v{i}]")
inputs+=["-loop","1","-t",str(END+X),"-i","end.png"]
fc.append(f"[{len(clips)}:v]fps=30,scale={W}:{H},setsar=1,format=yuv420p[v{len(clips)}]")
off=0; last="v0"; starts=[0]
for i in range(1,len(clips)+1):
    off+=clips[i-1][2]-X+X-X if False else 0
# durations with overlap
t=0
for i in range(1,len(clips)+1):
    t+=clips[i-1][2]-X
    starts.append(t)
    fc.append(f"[{last}][v{i}]xfade=transition=fade:duration={X}:offset={t}[x{i}]"); last=f"x{i}"
total=t+END
print("starts",starts,"total",total)
inputs+=["-i","grad.png"]
gi=len(clips)+1
fc.append(f"[{last}][{gi}:v]overlay=0:0[b]")
texts=[ # (text,t0,t1,size,y)
 ("Soy\nmillonaria.",0.25,2.9,190,880),
 ("Porque mi trabajo\nes darles un\nlugar seguro",3.0,5.65,104,1090),
 ("para abrirse,\na quienes tal vez\nno tienen uno.",5.75,8.35,104,1090),
 ("Verlos soltar\nes mi sueldo.",8.55,10.75,104,1160),
 ("Millonaria\nde corazón.",11.0,13.0,120,1120),
]
cur="b"; n=0
for k,(tx,a,b,sz,y) in enumerate(texts):
    al=f"if(lt(t,{a+0.3}),(t-{a})/0.3,if(gt(t,{b-0.25}),({b}-t)/0.25,1))"
    for j,line in enumerate(tx.split("\n")):
        open(f"t{n}.txt","w").write(line)
        yy=int(y+j*sz*1.2)
        fc.append(f"[{cur}]drawtext=fontfile={FB}:textfile=t{n}.txt:fontsize={sz}:fontcolor=white:x=(w-text_w)/2:y={yy}:shadowcolor=black@0.45:shadowx=0:shadowy=5:enable='between(t,{a},{b})':alpha='{al}'[T{n}]")
        cur=f"T{n}"; n+=1
e0=starts[-1]
open("e1.txt","w").write("Un Camino con Corazón"); open("e2.txt","w").write("yoga · escritura · comunidad")
fc.append(f"[{cur}]drawtext=fontfile={FB}:textfile=e1.txt:fontsize=58:fontcolor=0x5b6440:x=(w-text_w)/2:y=1180:enable='gte(t,{e0+0.2})':alpha='min(1,(t-{e0+0.2})/0.4)'[E1]")
fc.append(f"[E1]drawtext=fontfile={FM}:textfile=e2.txt:fontsize=40:fontcolor=0xa37390:x=(w-text_w)/2:y=1270:enable='gte(t,{e0+0.5})':alpha='min(1,(t-{e0+0.5})/0.4)'[out]")
cmd=["ffmpeg","-v","error","-y"]+inputs+["-filter_complex",";".join(fc),"-map","[out]","-t",str(total),"-c:v","libx264","-crf","17","-preset","medium","-pix_fmt","yuv420p","-movflags","+faststart","reel.mp4"]
subprocess.run(cmd,check=True)
