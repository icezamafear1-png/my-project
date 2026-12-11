"""ตัดต่อตอนที่ 1 ฉบับเต็ม (2 นาที) จากภาพนิ่ง 12 ช็อต + เสียงพากย์ + ซับ + ดนตรี

ใช้: python3 -I build_ep1_full.py
ต้องมี series/stills/ep1/s01.png ... s12.png และ series/voice/e1_*.mp3
ถ้ามีคลิปใน series/clips/ep1/ep1_sNN.mp4 จะใช้คลิปนั้นแทนภาพนิ่งของช็อต NN
"""
import subprocess, numpy as np, wave, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # series/
STILLS = os.path.join(ROOT, "stills", "ep1")
VOICE = os.path.join(ROOT, "voice")
CLIPS = os.path.join(ROOT, "clips", "ep1")  # วางคลิปที่ตัวละครขยับเป็น ep1_s09.mp4 ฯลฯ ช็อตที่ไม่มีคลิปจะใช้ภาพนิ่ง
OUT = os.path.join(ROOT, "ep1_full.mp4")
WORK = os.environ.get("WORK", "/tmp/claude-0/s/722588723495/scratchpad/ep1full")
os.makedirs(WORK, exist_ok=True)
FPS, SHOT = 24, 10
TOTAL = 12 * SHOT
GRADE = "eq=saturation=1.06:gamma=1.02,colorbalance=rs=.03:bs=-.02,vignette=PI/5"


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])


# (zoom_start, zoom_end, pan_x, pan_y) ต่อช็อต: pan เป็นสัดส่วนของพื้นที่ที่เลื่อนได้ (-1..1)
MOVES = [
    (1.00, 1.18, 0.0, 0.6),    # 1 มุมสูง ค่อย ๆ ดันเข้า
    (1.05, 1.20, 0.8, 0.0),    # 2 ภูเดินผ่านต้นไทร แพนขวา
    (1.18, 1.04, 0.0, 0.0),    # 3 ยายเรือน ถอยออก
    (1.00, 1.22, 0.0, 0.3),    # 4 แหวกใบเฟิร์น ดันเข้า
    (1.20, 1.06, -0.5, 0.0),   # 5 ประกายทองผ่านหน้า
    (1.00, 1.25, 0.0, 0.0),    # 6 วิ่งตามแสง ดันเข้าเร็ว
    (1.22, 1.00, 0.0, 0.0),    # 7 เปิดฉากน้ำตก ถอยออกกว้าง
    (1.00, 1.15, 0.0, 0.0),    # 8 แก้วดาราหันหลัง
    (1.04, 1.18, 0.0, -0.4),   # 9 เธอหันมา
    (1.15, 1.02, 0.0, 0.0),    # 10 ภูตะลึง
    (1.02, 1.16, 0.3, 0.0),    # 11 เห็นภาพวาด
    (1.00, 1.20, 0.0, 0.0),    # 12 สบตา
]


def clip_dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout)


def shot_from_clip(i, path):
    """ใช้คลิปจาก Flow/Kling แทนภาพนิ่ง: ตัดเสียงทิ้ง ยืดให้ยาวพอดี 10 วินาที แล้วปรับสีให้เข้ากับช็อตอื่น"""
    d = clip_dur(path)
    if d >= SHOT:
        speed = "setpts=PTS-STARTPTS"
    else:
        # ยืดคลิปสั้น (เช่น 5 หรือ 8 วินาที) ให้ยาว 10 วินาทีแบบสโลว์ แล้วเติมเฟรมกลางให้ลื่น
        speed = f"setpts={SHOT/d:.4f}*(PTS-STARTPTS),minterpolate=fps={FPS}:mi_mode=blend"
    vf = (f"{speed},scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps={FPS},{GRADE},"
          f"fade=in:d=0.6,fade=out:st={SHOT-0.6}:d=0.6,format=yuv420p")
    run(["ffmpeg", "-y", "-i", path, "-an", "-vf", vf, "-t", str(SHOT),
         "-c:v", "libx264", "-crf", "18", "-preset", "medium", f"{WORK}/s{i:02d}.mp4"])


def shot(i):
    clip = os.path.join(CLIPS, f"ep1_s{i:02d}.mp4")
    if os.path.exists(clip):
        print(f"ช็อต {i}: ใช้คลิป {clip}")
        return shot_from_clip(i, clip)
    print(f"ช็อต {i}: ใช้ภาพนิ่ง")
    z0, z1, px, py = MOVES[i - 1]
    n = SHOT * FPS
    p = f"(on/{n})"
    vf = (f"scale=3840:2160:force_original_aspect_ratio=increase:flags=lanczos,crop=3840:2160,"
          f"zoompan=z='{z0}+({z1}-{z0})*{p}':"
          f"x='(iw-iw/zoom)/2*(1+{px}*({p}-0.5))':y='(ih-ih/zoom)/2*(1+{py}*({p}-0.5))':"
          f"d={n}:s=1280x720:fps={FPS},{GRADE},"
          f"fade=in:d=0.6,fade=out:st={SHOT-0.6}:d=0.6,format=yuv420p")
    run(["ffmpeg", "-y", "-loop", "1", "-i", f"{STILLS}/s{i:02d}.png", "-vf", vf, "-t", str(SHOT),
         "-c:v", "libx264", "-crf", "18", "-preset", "medium", f"{WORK}/s{i:02d}.mp4"])


for i in range(1, 13):
    shot(i)
with open(f"{WORK}/list.txt", "w") as f:
    for i in range(1, 13):
        f.write(f"file 's{i:02d}.mp4'\n")
run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{WORK}/list.txt", "-c", "copy", f"{WORK}/video.mp4"])

# ---- ดนตรีและเสียงประกอบ สังเคราะห์เองทั้งหมด ----
sr = 44100
t = np.arange(int(TOTAL * sr)) / sr
rng = np.random.default_rng(7)


def env_at(st, en, a=1.5, r=1.5):
    m = (t >= st) & (t < en)
    tt = t[m] - st
    return m, tt, np.minimum(tt / a, 1) * np.minimum((en - st - tt) / r, 1)


# pad: Am F C G, เร่งจังหวะช่วงช็อต 6 (50-60s), เงียบช่วงช็อต 8 (70-80s), ธีมหลักขึ้นช็อต 12
chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
pad = np.zeros_like(t)
seg = 5.0
for k in range(int(TOTAL / seg)):
    st = k * seg
    if 70 <= st < 80:
        continue
    m, tt, e = env_at(st, min(st + seg + 1.5, TOTAL))
    for j, fr in enumerate(chords[k % 4]):
        pad[m] += e * (np.sin(2 * np.pi * fr * tt) + 0.3 * np.sin(2 * np.pi * fr * 2.003 * tt)) * (0.5 if j else 0.7)
pad /= np.max(np.abs(pad))
gain = np.full_like(t, 0.10)
gain[t >= 110] = 0.15                                            # ธีมหลักขึ้น
pad *= gain

# พิณ (ช็อต 1): โน้ตสั้น ๆ แบบดีด
pluck = np.zeros_like(t)
notes = [440, 523.25, 659.25, 587.33, 523.25, 440, 392, 440]
for k, fr in enumerate(notes):
    st = 1.0 + k * 1.1
    m = (t >= st) & (t < st + 1.6)
    tt = t[m] - st
    pluck[m] += np.exp(-tt * 3.5) * (np.sin(2 * np.pi * fr * tt) + 0.4 * np.sin(2 * np.pi * fr * 2 * tt))
# จังหวะเร่ง (ช็อต 6): เสียงกลองเบา ๆ
drum = np.zeros_like(t)
for bt in np.arange(50, 60, 0.5):
    m = (t >= bt) & (t < bt + 0.25)
    tt = t[m] - bt
    drum[m] += np.exp(-tt * 18) * np.sin(2 * np.pi * (90 - 40 * tt) * tt)
# ระฆังลม (ช็อต 4) และกระดิ่งแก้ว (ช็อต 5, 12)
bells = np.zeros_like(t)
for bt, fr in [(31, 1568), (32.3, 1760), (33.1, 2093), (35, 1568), (36.4, 1975), (37.8, 1760),
               (41, 2637), (42.2, 3136), (43.5, 2637), (45, 3520), (46.5, 2637),
               (111, 2637), (113, 3136), (115, 2637), (117, 3520)]:
    m = (t >= bt) & (t < bt + 2.5)
    tt = t[m] - bt
    bells[m] += np.exp(-tt * 2.0) * np.sin(2 * np.pi * fr * tt)
# ลม (ช็อต 4) และน้ำตก (ดังขึ้นตั้งแต่ช็อต 7)
noise = rng.standard_normal(len(t))
wind = np.convolve(noise, np.ones(200) / 200, mode="same")
wind *= ((t >= 30) & (t < 40)) * np.sin(np.pi * np.clip((t - 30) / 10, 0, 1))
water = np.convolve(rng.standard_normal(len(t)), np.ones(40) / 40, mode="same")
wenv = np.clip((t - 58) / 4, 0, 1)
wenv = np.where((t >= 70) & (t < 80), 1.25, wenv)              # ช็อต 8 เหลือแต่เสียงน้ำ

mix = (pad + 0.08 * pluck / np.max(np.abs(pluck)) + 0.12 * drum / np.max(np.abs(drum))
       + 0.05 * bells / np.max(np.abs(bells)) + 0.05 * wind / (np.max(np.abs(wind)) + 1e-9)
       + 0.05 * water / np.max(np.abs(water)) * wenv)
mix *= np.minimum(t / 2, 1) * np.minimum((TOTAL - t) / 4, 1)
pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
with wave.open(f"{WORK}/music.wav", "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())

# ---- เสียงพากย์ ----
VO = [  # (ไฟล์, เวลาเริ่ม, ผู้พูด, ซับ)
    ("e1_02", 12.5, "ภู", "เขาว่ากันว่าน้ำตกนี้ไม่มีอยู่จริง"),
    ("e1_03", 22.5, "ยายเรือน", "เข้าไปแล้ว อย่าลืมทางกลับนะหลาน"),
    ("e1_09", 83.5, "แก้วดารา", "มนุษย์มาถึงที่นี่ได้อย่างไร"),
    ("e1_10", 93.5, "ภู", "ผม… หลงทางมาครับ"),
    ("e1_11", 104.0, "แก้วดารา", "เจ้าวาดที่นี่ ทั้งที่ยังไม่เคยเห็น"),
]
inputs, filt = ["-i", f"{WORK}/music.wav"], []
for i, (n, st, _, _) in enumerate(VO, 1):
    inputs += ["-i", f"{VOICE}/{n}.mp3"]
    filt.append(f"[{i}:a]aresample=44100,aecho=0.8:0.5:60:0.12,adelay={int(st*1000)}:all=1,volume=1.4[v{i}]")
filt.append("[0:a]" + "".join(f"[v{i}]" for i in range(1, len(VO) + 1)) +
            f"amix=inputs={len(VO)+1}:normalize=0,alimiter=limit=0.9[a]")
run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[a]",
     "-t", str(TOTAL), "-ac", "2", f"{WORK}/audio.wav"])


# ---- ซับ ----
def ts(s):
    return f"{int(s//3600)}:{int(s%3600//60):02d}:{s%60:05.2f}"


def dur(n):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 f"{VOICE}/{n}.mp3"], capture_output=True, text=True).stdout)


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
ass += f"Dialogue: 0,{ts(1.5)},{ts(8.0)},Title,,0,0,0,,{{\\fad(1000,800)\\pos(640,320)}}ใต้น้ำตกจันทร์เพ็ญ\n"
ass += f"Dialogue: 0,{ts(2.5)},{ts(8.0)},Ep,,0,0,0,,{{\\fad(1000,800)\\pos(640,420)}}ตอนที่ 1  ·  ทางเข้าป่า\n"
for n, st, who, line in VO:
    ass += (f"Dialogue: 0,{ts(st)},{ts(st + dur(n) + 0.4)},Sub,,0,0,0,,{{\\fad(250,250)}}"
            f"{{\\c&H0090D8F8&}}{who}:{{\\c&H00FFFFFF&}} {line}\n")
ass += f"Dialogue: 0,{ts(114.0)},{ts(119.5)},Ep,,0,0,0,,{{\\fad(800,800)\\pos(640,640)}}ติดตามตอนต่อไป...\n"
open(f"{WORK}/subs.ass", "w", encoding="utf-8").write(ass)

run(["ffmpeg", "-y", "-i", f"{WORK}/video.mp4", "-i", f"{WORK}/audio.wav",
     "-vf", f"ass={WORK}/subs.ass", "-map", "0:v", "-map", "1:a",
     "-c:v", "libx264", "-crf", "20", "-preset", "medium",
     "-c:a", "aac", "-b:a", "160k", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
     "-shortest", "-movflags", "+faststart", OUT])
print("done", OUT)
