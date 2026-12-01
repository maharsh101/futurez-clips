import json,subprocess,os,sys
W=json.load(open('willie-clips.json'))
for n,(a,d) in W.items():
    vf=("[0:v]fps=30,split=3[s1][s2][s3];"
        "[s1]crop=608:619:1312:110,scale=1080:1100:flags=lanczos,eq=contrast=1.04:saturation=1.1[top];"
        "[s2]crop=553:840:30:0,scale=538:820:flags=lanczos,eq=contrast=1.04:saturation=1.1[bl];"
        "[s3]crop=553:840:720:0,scale=538:820:flags=lanczos,eq=contrast=1.04:saturation=1.1[br];"
        "color=c=0x0D0D0C:s=1080x1920:r=30[bg];"
        "[bg][top]overlay=0:0:shortest=1[t1];[t1][bl]overlay=0:1100[t2];[t2][br]overlay=542:1100,"
        "drawbox=x=0:y=1096:w=1080:h=8:color=0xD4FF3A:t=fill,setsar=1[out]")
    tmp=f'split-{n}.tmp.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-ss',str(a),'-t',str(d),'-i','willie.mp4','-filter_complex',vf,'-map','[out]','-map','0:a',
      '-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-af','loudnorm=I=-14:TP=-1.5:LRA=11','-movflags','+faststart',tmp],check=True)
    os.replace(tmp,f'split-{n}.mp4');print('done',n)
