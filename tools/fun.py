"""Futurez Media "fun" finisher: jump cuts + speed + punch-in zooms + bouncing captions + progress bar.

usage: python3 fun.py split_clip.mp4 captions.srt out.mp4 "HOOK 1" "HOOK 2" --start S --end E [--speed 1.08]
The split clip is the 1080x1920 split-screen render; the SRT is CapCut's export for that clip.
"""
import argparse, re, subprocess, os

ap = argparse.ArgumentParser()
ap.add_argument('clip'); ap.add_argument('srt'); ap.add_argument('out'); ap.add_argument('h1'); ap.add_argument('h2')
ap.add_argument('--start', type=float, required=True); ap.add_argument('--end', type=float, required=True)
ap.add_argument('--speed', type=float, default=1.08)
ap.add_argument('--fonts', default=os.path.dirname(os.path.abspath(__file__)))
ap.add_argument('--mb', type=float, default=23.0)
a = ap.parse_args()
WHITE, LIME, DARK = '&H00FFFFFF', '&H003AFFD4', '&H000D0D0C'
HOOK_END = 3.0

def t2s(t):
    h, m, s = t.replace(',', '.').split(':'); return int(h) * 3600 + int(m) * 60 + float(s)
def ts(x):
    x = max(0.0, x); return f'{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}'

# --- 1. find speech spans inside [start, end] from the audio (silence = cut) ---
err = subprocess.run(['ffmpeg', '-hide_banner', '-ss', str(a.start), '-t', str(a.end - a.start), '-i', a.clip,
                      '-af', 'silencedetect=noise=-32dB:d=0.18', '-f', 'null', '-'], capture_output=True, text=True).stderr
starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', err)]
ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', err)]
dur = a.end - a.start
sil = []
for i, s in enumerate(starts):
    e = ends[i] if i < len(ends) else dur
    s2, e2 = s + 0.07, e - 0.07                 # keep a sliver of air so words aren't clipped
    if e2 - s2 > 0.08: sil.append((s2, e2))
keep, cur = [], 0.0
for s, e in sil:
    if s > cur: keep.append((cur, s))
    cur = max(cur, e)
if cur < dur: keep.append((cur, dur))
keep = [(s, e) for s, e in keep if e - s > 0.12]

def remap(t):
    """source time (relative to start) -> output time (after cuts and speed)."""
    out = 0.0
    for s, e in keep:
        if t < s: return out / a.speed
        if t <= e: return (out + t - s) / a.speed
        out += e - s
    return out / a.speed
total = remap(dur)

# --- 2. words from SRT, remapped ---
words = []
for blk in re.split(r'\n\s*\n', open(a.srt, encoding='utf-8-sig').read().strip()):
    L = blk.strip().splitlines()
    if len(L) < 3: continue
    s, e = [t2s(x.strip()) for x in L[1].split('-->')]
    toks = ' '.join(L[2:]).split(); wts = [len(t) + 2 for t in toks]; tot = sum(wts); c = s
    for t, w in zip(toks, wts):
        d = (e - s) * w / tot
        if a.start - 0.05 <= c < a.end: words.append([t, remap(c - a.start), remap(c + d - a.start)])
        c += d
chunks, cur = [], []
for w in words:
    if cur and (len(cur) == 3 or w[1] - cur[-1][2] > 0.3): chunks.append(cur); cur = []
    cur.append(w)
if cur: chunks.append(cur)

# --- 3. captions + hook (ASS) ---
fs_hook = int(min(92, 960 / (0.40 * max(len(a.h1), len(a.h2)))))
y2 = 1105 + int(fs_hook * 1.45)
hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Plus Jakarta Sans ExtraBold,108,{WHITE},{WHITE},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,8,5,5,40,40,0,1
Style: W,Plus Jakarta Sans ExtraBold,{fs_hook},{DARK},{DARK},{WHITE},{WHITE},-1,0,0,0,100,100,0,0,3,24,0,5,40,40,0,1
Style: L,Plus Jakarta Sans ExtraBold,{fs_hook},{DARK},{DARK},{LIME},{LIME},-1,0,0,0,100,100,0,0,3,24,0,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ev = [f"Dialogue: 2,{ts(0)},{ts(HOOK_END)},W,,0,0,0,,{{\\an7\\pos(0,1030)\\bord0\\shad0\\1c&H0C0D0D&\\fad(0,200)\\p1}}m 0 0 l 1080 0 1080 {y2 - 1030 + 75} 0 {y2 - 1030 + 75}{{\\p0}}",
      f"Dialogue: 3,{ts(0)},{ts(HOOK_END)},W,,0,0,0,,{{\\pos(540,1105)\\fad(0,200)\\fscx60\\fscy60\\t(0,140,\\fscx108\\fscy108)\\t(140,240,\\fscx100\\fscy100)}}{a.h1}",
      f"Dialogue: 3,{ts(0.12)},{ts(HOOK_END)},L,,0,0,0,,{{\\pos(540,{y2})\\fad(0,200)\\fscx60\\fscy60\\t(0,140,\\fscx108\\fscy108)\\t(140,240,\\fscx100\\fscy100)}}{a.h2}"]
for k, ch in enumerate(chunks):
    c_end = min(chunks[k + 1][0][1] if k + 1 < len(chunks) else ch[-1][2] + 0.25, ch[-1][2] + 0.35, total)
    for j, w in enumerate(ch):
        st = w[1]; en = ch[j + 1][1] if j + 1 < len(ch) else c_end
        if en <= HOOK_END: continue
        st = max(st, HOOK_END)
        txt = ' '.join((f"{{\\c{LIME}&}}{x[0].upper()}{{\\c{WHITE}&}}" if jj == j else x[0].upper()) for jj, x in enumerate(ch))
        pop = '\\fscx70\\fscy70\\t(0,90,\\fscx110\\fscy110)\\t(90,160,\\fscx100\\fscy100)' if (j == 0 or st == HOOK_END) else ''
        ev.append(f"Dialogue: 1,{ts(st)},{ts(en)},Cap,,0,0,0,,{{\\pos(540,1100){pop}}}{txt}")
ass = a.out + '.ass'; open(ass, 'w').write(hdr + '\n'.join(ev) + '\n')

# --- 4. video: per-segment trim, alternating punch-in zoom, concat, speed, captions, progress bar ---
parts, zoom_on, acc, n = [], False, 0.0, len(keep)
fc = []
for i, (s, e) in enumerate(keep):
    if acc > 2.2: zoom_on, acc = not zoom_on, 0.0
    acc += e - s
    z = 1.14 if zoom_on else 1.0
    crop = f",crop=iw/{z}:ih/{z}:(iw-iw/{z})/2:(ih-ih/{z})*0.25,scale=1080:1920" if z > 1 else ''
    fc.append(f"[0:v]trim={a.start + s:.3f}:{a.start + e:.3f},setpts=PTS-STARTPTS{crop},setsar=1[v{i}];"
              f"[0:a]atrim={a.start + s:.3f}:{a.start + e:.3f},asetpts=PTS-STARTPTS[a{i}];")
fc.append(''.join(f'[v{i}][a{i}]' for i in range(n)) + f"concat=n={n}:v=1:a=1[vc][ac];")
fc.append(f"[vc]setpts=PTS/{a.speed},fps=30,subtitles={ass}:fontsdir={a.fonts}[vs];")
fc.append(f"color=c=0xD4FF3A:s=1080x10:r=30[bar];[vs][bar]overlay=x='-W+W*t/{total:.3f}':y=1910:shortest=1[v];")
fc.append(f"[ac]atempo={a.speed}[au]")
vb = int((a.mb * 8 * 1024 * 1024 / total - 160000) / 1000)
tmp = a.out + '.tmp.mp4'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.clip, '-filter_complex', ''.join(fc), '-map', '[v]', '-map', '[au]',
                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-maxrate', f'{vb}k', '-bufsize', f'{2 * vb}k', '-pix_fmt', 'yuv420p',
                '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', tmp], check=True)
os.replace(tmp, a.out)
print('done', a.out, f'{total:.1f}s', f'{len(keep)} cuts', f'{os.path.getsize(a.out) / 1e6:.1f} MB')
