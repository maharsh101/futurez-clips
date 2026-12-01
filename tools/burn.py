"""Futurez Media clip finisher.

Takes a split-screen clip + the SRT CapCut exported for it, and renders the final Reel:
  - cover hook (white + lime boxes on a dark band over the seam) for the first 3.8 s
  - word-highlight captions (3 words max, active word lime) centred on the seam
  - optional watermark image (campaigns that require one)
  - optional trim of the first `start` seconds (to cut a half-sentence)
  - H.264 capped so the file lands under ~23 MB for GitHub/Buffer hosting

usage: python3 burn.py clip.mp4 captions.srt out.mp4 "HOOK LINE 1" "HOOK LINE 2" [--start 0.8] [--wm wm.png] [--fonts DIR]
"""
import argparse, re, subprocess, os, json

ap = argparse.ArgumentParser()
ap.add_argument('clip'); ap.add_argument('srt'); ap.add_argument('out'); ap.add_argument('h1'); ap.add_argument('h2')
ap.add_argument('--start', type=float, default=0.0)
ap.add_argument('--end', type=float, default=None, help='cut the clip at this time (source seconds)')
ap.add_argument('--wm', default=None); ap.add_argument('--fonts', default=os.path.dirname(os.path.abspath(__file__)))
ap.add_argument('--mb', type=float, default=23.0)
a = ap.parse_args()

HOOK_END = 3.8
WHITE, LIME, DARK = '&H00FFFFFF', '&H003AFFD4', '&H000D0D0C'

def t2s(t):
    h, m, s = t.replace(',', '.').split(':'); return int(h) * 3600 + int(m) * 60 + float(s)
def ts(x):
    x = max(0.0, x); return f'{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}'

# 1. SRT segments -> word timings (spread each segment's time over its words by length)
words = []
for blk in re.split(r'\n\s*\n', open(a.srt, encoding='utf-8-sig').read().strip()):
    lines = blk.strip().splitlines()
    if len(lines) < 3: continue
    s, e = [t2s(x.strip()) for x in lines[1].split('-->')]
    toks = ' '.join(lines[2:]).split()
    if not toks: continue
    weights = [len(t) + 2 for t in toks]; tot = sum(weights); cur = s
    for t, w in zip(toks, weights):
        d = (e - s) * w / tot; words.append([t, cur, cur + d]); cur += d

dur_src = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', a.clip], capture_output=True, text=True).stdout)
end = a.end if a.end else dur_src
dur = end - a.start
words = [[w, s - a.start, e - a.start] for w, s, e in words if s >= a.start - 0.05 and s < end]

# 2. chunk into <=3 words, break at pauses > 0.35 s
chunks, cur = [], []
for i, w in enumerate(words):
    if cur and (len(cur) == 3 or w[1] - cur[-1][2] > 0.35): chunks.append(cur); cur = []
    cur.append(w)
if cur: chunks.append(cur)

fs_hook = int(min(92, 960 / (0.40 * max(len(a.h1), len(a.h2)))))
hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Plus Jakarta Sans ExtraBold,104,{WHITE},{WHITE},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,7,4,5,40,40,0,1
Style: W,Plus Jakarta Sans ExtraBold,{fs_hook},{DARK},{DARK},{WHITE},{WHITE},-1,0,0,0,100,100,0,0,3,24,0,5,40,40,0,1
Style: L,Plus Jakarta Sans ExtraBold,{fs_hook},{DARK},{DARK},{LIME},{LIME},-1,0,0,0,100,100,0,0,3,24,0,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ev = []
y2 = 1105 + int(fs_hook * 1.45)
ev.append(f"Dialogue: 2,{ts(0)},{ts(HOOK_END)},W,,0,0,0,,{{\\an7\\pos(0,1030)\\bord0\\shad0\\1c&H0C0D0D&\\fad(0,250)\\p1}}m 0 0 l 1080 0 1080 {y2 - 1030 + 75} 0 {y2 - 1030 + 75}{{\\p0}}")
ev.append(f"Dialogue: 3,{ts(0)},{ts(HOOK_END)},W,,0,0,0,,{{\\pos(540,1105)\\fad(0,250)}}{a.h1}")
ev.append(f"Dialogue: 3,{ts(0)},{ts(HOOK_END)},L,,0,0,0,,{{\\pos(540,{y2})\\fad(0,250)}}{a.h2}")
for k, ch in enumerate(chunks):
    c_end = chunks[k + 1][0][1] if k + 1 < len(chunks) else ch[-1][2] + 0.3
    c_end = min(c_end, ch[-1][2] + 0.4, dur)
    for j, w in enumerate(ch):
        st = w[1]; en = ch[j + 1][1] if j + 1 < len(ch) else c_end
        if en <= HOOK_END: continue
        st = max(st, HOOK_END)
        txt = ' '.join((f"{{\\c{LIME}&}}{x[0].upper()}{{\\c{WHITE}&}}" if jj == j else x[0].upper()) for jj, x in enumerate(ch))
        ev.append(f"Dialogue: 1,{ts(st)},{ts(en)},Cap,,0,0,0,,{{\\pos(540,1100)}}{txt}")
ass = a.out + '.ass'
open(ass, 'w').write(hdr + '\n'.join(ev) + '\n')

# 3. render (two-pass to target size)
vf = f"subtitles={ass}:fontsdir={a.fonts}"
inputs = ['-ss', f'{a.start:.3f}', '-t', f'{dur:.3f}', '-i', a.clip]
fc = None
if a.wm:
    inputs += ['-i', a.wm]
    fc = f"[1:v]scale=420:-1[wm];[0:v][wm]overlay=W-w-36:300,{vf}[v]"
vb = int((a.mb * 8 * 1024 * 1024 / dur - 160000) / 1000)
common = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-maxrate', f'{vb}k', '-bufsize', f'{2*vb}k', '-pix_fmt', 'yuv420p']
vargs = (['-filter_complex', fc, '-map', '[v]', '-map', '0:a'] if fc else ['-vf', vf])
tmp = a.out + '.tmp.mp4'
subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, *vargs, *common, '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', tmp], check=True)
os.replace(tmp, a.out)
print('done', a.out, f'{os.path.getsize(a.out) / 1e6:.1f} MB')
