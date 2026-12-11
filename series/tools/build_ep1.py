import subprocess, numpy as np, wave, os, sys
VO_DIR = sys.argv[1] if len(sys.argv) > 1 else "tts"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/home/user/my-project/series/ep1_teaser.mp4"
SKIP_VIDEO = os.path.exists("seg/video.mp4") and "--rebuild" not in sys.argv
W = "/tmp/claude-0/s/722588723495/scratchpad"
os.chdir(W)
os.makedirs("seg", exist_ok=True)
FPS = 24
GRADE = "eq=saturation=1.08:gamma=1.03,colorbalance=rs=.04:bs=-.03,vignette=PI/5"

def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

def kb(name, crop, dur, z0, z1, dx=0.0):
    """Ken Burns on a crop of wide.png; crop=(x,y,w,h); dx = pan fraction across the crop"""
    x, y, w, h = crop
    n = dur * FPS
    vf = (f"crop={w}:{h}:{x}:{y},scale=3840:2160:flags=lanczos,"
          f"zoompan=z='{z0}+({z1}-{z0})*on/{n}':"
          f"x='(iw-iw/zoom)/2+{dx}*(on/{n}-0.5)*(iw-iw/zoom)':y='(ih-ih/zoom)/2':"
          f"d={n}:s=1280x720:fps={FPS},gblur=sigma=0.6,{GRADE},"
          f"fade=in:d=0.8,fade=out:st={dur-0.8}:d=0.8,format=yuv420p")
    run(["ffmpeg", "-y", "-loop", "1", "-i", "wide.png", "-vf", vf, "-t", str(dur),
         "-c:v", "libx264", "-crf", "18", "-preset", "medium", f"seg/{name}.mp4"])

def build_video():
    # 1 title card (black, 6s) - text via ASS later
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=black:s=1280x720:r={FPS}:d=6",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "seg/s1.mp4"])
    kb("s2", (0, 40, 480, 270), 10, 1.0, 1.25, dx=1.6)      # forest trees, pan right
    kb("s3", (0, 360, 448, 252), 8, 1.25, 1.0)               # glowing flowers left, pull out
    kb("s4", (760, 40, 520, 292), 9, 1.0, 1.2, dx=-1.4)      # right forest, pan left
    # 5 original clip, 0.5x slow motion (20s)
    run(["ffmpeg", "-y", "-i", "src.mp4", "-an", "-vf",
         f"setpts=2.0*PTS,minterpolate=fps={FPS}:mi_mode=blend,{GRADE},"
         "fade=in:d=1,format=yuv420p", "-t", "20", "-c:v", "libx264", "-crf", "18", "seg/s5.mp4"])
    # 6 end freeze with slow push-in (7s)
    run(["ffmpeg", "-y", "-loop", "1", "-i", "end.png", "-vf",
         f"scale=3840:2160,zoompan=z='1+0.12*on/168':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=168:s=1280x720:fps={FPS},"
         f"{GRADE},fade=out:st=5:d=2,format=yuv420p", "-t", "7",
         "-c:v", "libx264", "-crf", "18", "seg/s6.mp4"])

    with open("seg/list.txt", "w") as f:
        for s in ["s1", "s2", "s3", "s4", "s5", "s6"]:
            f.write(f"file '{s}.mp4'\n")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "seg/list.txt", "-c", "copy", "seg/video.mp4"])

if not SKIP_VIDEO:
    build_video()
TOTAL = 60.0

# ---- music: soft pad (Am - F - C - G) + waterfall noise, all synthesized ----
sr = 44100
t = np.arange(int(TOTAL * sr)) / sr
chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
pad = np.zeros_like(t)
seg = 5.0
for i in range(int(TOTAL / seg) + 1):
    c = chords[i % 4]
    st, en = i * seg, min((i + 1) * seg + 1.5, TOTAL)
    m = (t >= st) & (t < en)
    tt = t[m] - st
    env = np.minimum(tt / 1.5, 1) * np.minimum((en - st - tt) / 1.5, 1)
    for k, fr in enumerate(c):
        pad[m] += env * (np.sin(2 * np.pi * fr * tt) + 0.3 * np.sin(2 * np.pi * fr * 2.003 * tt)) * (0.5 if k else 0.7)
# simple shimmer bell on the slow-mo section
for bt in np.arange(33, 53, 2.5):
    m = (t >= bt) & (t < bt + 2.4)
    tt = t[m] - bt
    pad[m] += 0.35 * np.exp(-tt * 2.2) * np.sin(2 * np.pi * 1318.5 * tt)
rng = np.random.default_rng(1)
noise = rng.standard_normal(len(t))
# low-pass the noise for a water rush
k = np.ones(40) / 40
water = np.convolve(noise, k, mode="same")
wenv = np.clip((t - 24) / 6, 0, 1) * 0.9 + 0.1          # waterfall gets louder as we approach
mix = 0.10 * pad / np.max(np.abs(pad)) + 0.05 * water / np.max(np.abs(water)) * wenv
mix *= np.minimum(t / 3, 1) * np.minimum((TOTAL - t) / 3, 1)
pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
with wave.open("seg/music.wav", "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())

# ---- voice-over placement ----
vo = [("l1", 7.0), ("l2", 17.0), ("l3", 25.5), ("l4", 34.5), ("l5", 41.5), ("l6", 47.0)]
inputs, filt = ["-i", "seg/music.wav"], []
for i, (n, st) in enumerate(vo, 1):
    inputs += ["-i", f"{VO_DIR}/{n}.mp3"]
    filt.append(f"[{i}:a]aresample=44100,aecho=0.8:0.5:60:0.15,adelay={int(st*1000)}:all=1,volume=1.4[v{i}]")
filt.append("[0:a]" + "".join(f"[v{i}]" for i in range(1, len(vo) + 1)) +
            f"amix=inputs={len(vo)+1}:normalize=0,alimiter=limit=0.9[a]")
run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[a]",
     "-t", str(TOTAL), "-ac", "2", "seg/audio.wav"])

# ---- subtitles (ASS, libass shapes Thai correctly) ----
def ts(s):
    return f"{int(s//3600)}:{int(s%3600//60):02d}:{s%60:05.2f}"
subs = [
    (7.0, 12.9, "ภู", "เขาว่ากันว่า... ลึกเข้าไปในป่าแห่งนี้ มีน้ำตกที่ไม่เคยมีใครหาเจอ"),
    (17.0, 21.1, "ยายเรือน", "เข้าไปแล้ว... อย่าลืมทางกลับนะหลาน"),
    (25.5, 29.8, "ภู", "ผมเดินตามแสงสีทองนั่นไป... จนได้ยินเสียงน้ำ"),
    (34.5, 39.5, "ภู", "วันนั้น ผมยังไม่รู้เลยว่า... ผมจะไม่อยากกลับออกไปอีกแล้ว"),
    (41.5, 45.3, "แก้วดารา", "ถ้าคืนจันทร์เพ็ญมาถึง... แล้วข้าลืมเจ้าล่ะ"),
    (47.0, 51.2, "ภู", "ผมจะวาดทุกอย่างไว้... ให้คุณจำผมได้อีกครั้ง"),
]
ass = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Kinnari,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,2.2,1.5,2,60,60,48,1
Style: Title,Kinnari,84,&H0060C8F0,&H00FFFFFF,&H00102030,&H00000000,1,0,0,0,100,100,2,0,1,2,0,5,40,40,40,1
Style: Ep,Kinnari,40,&H00E6F0F8,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,1,0,5,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ass += f"Dialogue: 0,{ts(0.6)},{ts(5.6)},Title,,0,0,0,,{{\\fad(900,700)\\pos(640,320)}}ใต้น้ำตกจันทร์เพ็ญ\n"
ass += f"Dialogue: 0,{ts(1.6)},{ts(5.6)},Ep,,0,0,0,,{{\\fad(900,700)\\pos(640,420)}}ตอนที่ 1  ·  ทางเข้าป่า\n"
def dur(n):
    return float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",f"{VO_DIR}/{n}.mp3"],capture_output=True,text=True).stdout)
subs = [(a, a + dur(n) + 0.3, who, line) for (a, _, who, line), (n, _) in zip(subs, vo)]
for a, b, who, line in subs:
    ass += f"Dialogue: 0,{ts(a)},{ts(b)},Sub,,0,0,0,,{{\\fad(250,250)}}{{\\c&H0090D8F8&}}{who}:{{\\c&H00FFFFFF&}} {line}\n"
ass += f"Dialogue: 0,{ts(54.0)},{ts(59.0)},Ep,,0,0,0,,{{\\fad(800,800)\\pos(640,640)}}ติดตามตอนต่อไป...\n"
open("seg/subs.ass", "w", encoding="utf-8").write(ass)

out = OUT
run(["ffmpeg", "-y", "-i", "seg/video.mp4", "-i", "seg/audio.wav", "-vf", "ass=seg/subs.ass",
     "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
     "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out])
print("done", out)
