"""ตัดต่อซีรีส์ "ใต้น้ำตกจันทร์เพ็ญ" ทีละตอน (ตอนละ 2 นาที) หรือรวมทั้งเรื่อง

ใช้:
  python3 -I build_episode.py 3        # ตัดต่อตอนที่ 3 -> series/ep3_full.mp4
  python3 -I build_episode.py all      # ตัดต่อทั้ง 5 ตอน แล้วรวมเป็น series/full_series.mp4
  python3 -I build_episode.py join     # รวม ep1..ep5_full.mp4 ที่มีอยู่แล้วเป็นเรื่องเดียว
  python3 -I build_episode.py stems    # แยกวิดีโอ เสียงพูด ดนตรี เสียงประกอบ ไว้ตัดเองใน series/capcut/ (ต้อง build ก่อน)

ต่อช็อต: ถ้ามีคลิป series/clips/epN/epN_sNN.mp4 จะใช้คลิปนั้น ถ้าไม่มีจะใช้ภาพนิ่ง series/stills/epN/sNN.png
ดนตรีกับเสียงประกอบมาจาก series/audio/ (ElevenLabs) ถ้าไม่มีไฟล์จะสังเคราะห์ด้วย numpy แทน\nเสียงพากย์มาจาก series/voice/eN_*.mp3
"""
import subprocess, numpy as np, wave, os, sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # series/
VOICE = os.path.join(ROOT, "voice")
WORK_BASE = os.environ.get("WORK", "/tmp/claude-0/s/722588723495/scratchpad/build")
FPS, SHOT, N = 24, 10, 12
TOTAL = N * SHOT
GRADE = "eq=saturation=1.06:gamma=1.02,colorbalance=rs=.03:bs=-.02,vignette=PI/5"
SR = 44100
# ประโยควอยซ์โอเวอร์ (เสียงในหัว/เล่าเรื่อง) ไม่ใส่เสียงก้อง
NARRATION = {"e1_02", "e3_05", "e3_06", "e4_02", "e4_03"}

# ---------------------------------------------------------------------------
# บทของแต่ละตอน
#   vo: (ไฟล์เสียง, ช็อต, ผู้พูด, ซับ)  ไฟล์ที่ลงท้าย a/b ในช็อตเดียวกันจะเรียงต่อกัน
#   cards: ตัวหนังสือบนจอ (ข้อความ, เริ่ม, จบ)
#   music: ตัวคูณความดังของดนตรีเป็นช่วง (เริ่ม, จบ, ความดัง)  0 = เงียบ
#   minor_from: เปลี่ยนคอร์ดเป็นโทนเศร้าตั้งแต่วินาทีนี้
#   drum / wind / crickets: ช่วงเวลา (เริ่ม, จบ)   bells: เวลาที่กระดิ่งดัง
#   water: (เริ่ม, ความดัง) เสียงน้ำตกจากวินาทีนี้ไป
# ---------------------------------------------------------------------------
EPISODES = {
    1: dict(
        track="main", sfx=[('chimes', 31, 0.8, 10), ('sparkle', 40, 0.9, 4), ('chimes', 41, 0.6, 8), ('running', 50, 0.9, 10), ('book_drop', 91.0, 1.0, 2), ('chimes', 111, 0.7, 9), ('forest_dawn', 0, 0.7, 58)],
        name="ทางเข้าป่า",
        vo=[("e1_02", 2, "ภู", "เขาว่ากันว่าน้ำตกนี้ไม่มีอยู่จริง"),
            ("e1_03", 3, "ยายเรือน", "เข้าไปแล้ว อย่าลืมทางกลับนะหลาน"),
            ("e1_09", 9, "แก้วดารา", "มนุษย์มาถึงที่นี่ได้อย่างไร"),
            ("e1_10", 10, "ภู", "ผม… หลงทางมาครับ"),
            ("e1_11", 11, "แก้วดารา", "เจ้าวาดที่นี่ ทั้งที่ยังไม่เคยเห็น")],
        music=[(0, 70, 1.0), (70, 80, 0.0), (80, 110, 1.0), (110, 120, 1.5)],
        pluck=True, drum=[(50, 60)], wind=[(30, 40)],
        bells=[31, 32.3, 33.1, 35, 36.4, 37.8, 41, 42.2, 43.5, 45, 46.5, 111, 113, 115, 117],
        water=[(58, 1.0), (70, 1.25), (80, 1.0)],
    ),
    2: dict(
        track="main", sfx=[('bloom', 59.5, 1.0, 5), ('chimes', 61, 0.6, 8), ('sparkle', 62, 0.7, 4)],
        name="ดอกจันทร์ผา", title_pos=(960, 200),
        vo=[("e2_02", 2, "แก้วดารา", "เจ้าหลับเหมือนคนไม่เคยได้พักมาทั้งชีวิต"),
            ("e2_03", 3, "ภู", "ที่นี่… เงียบจนลืมว่าข้างนอกวุ่นวายแค่ไหน"),
            ("e2_04", 4, "แก้วดารา", "มาเถิด ข้าจะพาไปดูสิ่งที่มนุษย์ไม่เคยเห็น"),
            ("e2_06", 6, "แก้วดารา", "นี่คือดอกจันทร์ผา จะบานเฉพาะยามที่จันทร์ส่องถึง"),
            ("e2_08", 8, "ภู", "อยู่นิ่ง ๆ นะครับ… สวยจนวาดไม่ทัน"),
            ("e2_09", 9, "แก้วดารา", "เจ้าวาดข้าสวยกว่าตัวจริง"),
            ("e2_10", 10, "ภู", "ผมวาดได้แค่ครึ่งเดียวของตัวจริงเองครับ"),
            ("e2_12a", 12, "ภู", "แก้วดารา… ดอกไม้นั่น"),
            ("e2_12b", 12, "แก้วดารา", "ดึกแล้ว… เจ้าควรพักเถิด")],
        music=[(0, 40, 0.8), (40, 60, 1.0), (60, 70, 1.5), (70, 100, 1.0), (100, 110, 0.0), (110, 120, 0.6)],
        minor_from=100, birds=[(0, 30)], wind=[(100, 112)],
        bells=[60.5, 61.8, 63, 64.5, 66, 67.5],
        water=[(0, 0.8)],
    ),
    3: dict(
        track="mystery", title_pos=(960, 210), sfx=[('running', 70, 0.9, 10), ('chimes', 112, 0.6, 8)],
        name="คำสาป",
        vo=[("e3_02", 2, "ยายเรือน", "กลับมาแล้วหรือหลาน… ไม่ใช่ทุกคนหรอกนะ ที่เข้าไปแล้วได้ออกมา"),
            ("e3_03", 3, "ภู", "ยายครับ ดอกไม้ในป่านั่น ทำไมมันเหี่ยวเวลาเธอยิ้ม"),
            ("e3_04", 4, "ยายเรือน", "เพราะผู้พิทักษ์ห้ามมีหัวใจให้มนุษย์"),
            ("e3_05", 5, "ยายเรือน", "ถ้ารัก ป่าจะเอาความทรงจำนั้นคืนไป…"),
            ("e3_06", 6, "ยายเรือน", "…ในคืนจันทร์เพ็ญ เธอจะจำเจ้าไม่ได้อีกเลย"),
            ("e3_07a", 7, "ภู", "จันทร์เพ็ญ… อีกกี่คืนครับ"),
            ("e3_07b", 7, "ยายเรือน", "สามคืน"),
            ("e3_10", 10, "ภู", "ทำไมไม่บอกผม"),
            ("e3_11", 11, "แก้วดารา", "ถ้าข้าจะลืมเจ้า… ข้าก็ไม่อยากให้เจ้าต้องเจ็บ กลับไปเสียเถิด"),
            ("e3_12", 12, "ภู", "ผมไม่ไปไหนทั้งนั้น")],
        music=[(0, 40, 0.6), (40, 70, 0.9), (70, 80, 1.2), (80, 110, 0.8), (110, 120, 1.4)],
        minor_from=30, drum=[(70, 80)], footsteps=[(0, 9)],
        bells=[112, 114, 116],
        water=[(80, 1.0)],
    ),
    4: dict(
        track="sad", sfx=[('page_turn', 60.3, 1.0, 9.5), ('chimes', 103, 0.6, 8)],
        name="สามคืนสุดท้าย",
        title_at=(0.5, 4.8), title_pos=(640, 540),
        cards=[("คืนที่หนึ่ง", 5.2, 9.6), ("คืนที่สอง", 30.5, 35.0), ("คืนที่สาม", 70.5, 75.0)],
        vo=[("e4_02", 2, "ภู", "ผมตัดสินใจวาดทุกอย่างไว้…"),
            ("e4_03", 3, "ภู", "…ทุกเสียงหัวเราะ ทุกคำที่เธอพูด"),
            ("e4_05a", 5, "แก้วดารา", "ภู… ชื่อเจ้าแปลว่าอะไร"),
            ("e4_05b", 5, "ภู", "ภูเขาครับ"),
            ("e4_06", 6, "แก้วดารา", "ข้าจะพยายามจำภูเขาลูกนี้ไว้ให้ได้"),
            ("e4_10", 10, "แก้วดารา", "ถ้าคืนพรุ่งนี้ข้ามองเจ้าเหมือนคนแปลกหน้า…"),
            ("e4_11", 11, "ภู", "ผมจะแนะนำตัวใหม่ทุกวัน จนกว่าคุณจะจำได้")],
        music=[(0, 30, 1.1), (30, 70, 0.9), (70, 110, 0.8), (110, 120, 1.0)],
        minor_from=70, crickets=[(30, 70)], wind=[(80, 92)], pluck=True,
        page_flips=[61.0, 62.2, 63.3, 64.5, 65.6, 66.8, 68.0],
        bells=[103, 105, 107],
        water=[(0, 0.6), (70, 0.9)],
    ),
    5: dict(
        track="finale", sfx=[('glass_shatter', 12.0, 1.0, 3), ('page_turn', 51, 1.0, 9.5), ('bloom', 79.5, 1.1, 5), ('chimes', 82, 0.7, 8), ('sparkle', 84, 0.7, 4), ('chimes', 111, 0.7, 9)],
        name="จันทร์เพ็ญ",
        ending=("ใต้น้ำตกจันทร์เพ็ญ", "จบบริบูรณ์"),
        vo=[("e5_03", 3, "แก้วดารา", "มนุษย์… มาถึงที่นี่ได้อย่างไร"),
            ("e5_04", 4, "ภู", "ผมชื่อภูครับ… ผมหลงทางมา"),
            ("e5_05", 5, "ภู", "ผมมีอะไรอยากให้คุณดู"),
            ("e5_07", 7, "แก้วดารา", "นี่… ข้าหรือ"),
            ("e5_10", 10, "แก้วดารา", "ภู… ภูเขาของข้า"),
            ("e5_11", 11, "ภู", "ผมบอกแล้ว ว่าผมจะไม่ไปไหน")],
        music=[(0, 20, 0.0), (20, 70, 0.35), (70, 80, 0.9), (80, 120, 1.6)],
        minor_from=0, major_from=70, pluck=True,
        bells=[82, 83.2, 84.4, 86, 87.5, 111, 113, 115, 117],
        shatter=[12.0], page_flips=[52.0, 54.5, 57.0, 60.5, 62.5],
        water=[(0, 1.2), (20, 0.8)],
    ),
}

# การขยับกล้องสำหรับช็อตที่ใช้ภาพนิ่ง (zoom เริ่ม, zoom จบ, แพนแนวนอน, แพนแนวตั้ง)
MOVES = [(1.00, 1.18, 0.0, 0.6), (1.05, 1.20, 0.8, 0.0), (1.18, 1.04, 0.0, 0.0), (1.00, 1.22, 0.0, 0.3),
         (1.20, 1.06, -0.5, 0.0), (1.00, 1.25, 0.0, 0.0), (1.22, 1.00, 0.0, 0.0), (1.00, 1.15, 0.0, 0.0),
         (1.04, 1.18, 0.0, -0.4), (1.15, 1.02, 0.0, 0.0), (1.02, 1.16, 0.3, 0.0), (1.00, 1.20, 0.0, 0.0)]


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout)


def make_shot(ep, i, work):
    out = f"{work}/s{i:02d}.mp4"
    clip = os.path.join(ROOT, "clips", f"ep{ep}", f"ep{ep}_s{i:02d}.mp4")
    fades = f"fade=in:d=0.6,fade=out:st={SHOT-0.6}:d=0.6,format=yuv420p"
    if os.path.exists(clip):
        # ยืดคลิป 5 วินาทีเป็น 10 วินาที โดยสร้างเฟรมกลางจากการเคลื่อนไหว (mci) ภาพจะไม่ซ้อนเป็นเงา
        # ขั้นนี้ช้า (ราว 3 นาทีต่อคลิป) จึงเก็บผลไว้ใน cache ใช้ซ้ำได้จนกว่าไฟล์คลิปจะเปลี่ยน
        cache = f"{WORK_BASE}/cache/ep{ep}_s{i:02d}_{int(os.path.getmtime(clip))}.mp4"
        if not os.path.exists(cache):
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            d = duration(clip)
            speed = ("setpts=PTS-STARTPTS" if d >= SHOT else
                     f"setpts={SHOT/d:.4f}*(PTS-STARTPTS),"
                     f"minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1")
            run(["ffmpeg", "-y", "-i", clip, "-an", "-vf",
                 f"scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,{speed}",
                 "-t", str(SHOT), "-c:v", "libx264", "-crf", "16", "-preset", "fast", cache + ".tmp.mp4"])
            os.replace(cache + ".tmp.mp4", cache)
        run(["ffmpeg", "-y", "-i", cache, "-vf", f"fps={FPS},tpad=stop_mode=clone:stop_duration=1,{GRADE},{fades}", "-t", str(SHOT),
             "-c:v", "libx264", "-crf", "18", "-preset", "medium", out])
        return "คลิป"
    z0, z1, px, py = MOVES[i - 1]
    n = SHOT * FPS
    p = f"(on/{n})"
    vf = (f"scale=3840:2160:force_original_aspect_ratio=increase:flags=lanczos,crop=3840:2160,"
          f"zoompan=z='{z0}+({z1}-{z0})*{p}':"
          f"x='(iw-iw/zoom)/2*(1+{px}*({p}-0.5))':y='(ih-ih/zoom)/2*(1+{py}*({p}-0.5))':"
          f"d={n}:s=1280x720:fps={FPS},{GRADE},{fades}")
    run(["ffmpeg", "-y", "-loop", "1", "-i", os.path.join(ROOT, "stills", f"ep{ep}", f"s{i:02d}.png"),
         "-vf", vf, "-t", str(SHOT), "-c:v", "libx264", "-crf", "18", "-preset", "medium", out])
    return "ภาพนิ่ง"


def smooth(x, k):
    """ค่าเฉลี่ยเคลื่อนที่กว้าง k ตัวอย่าง (เร็วกว่า np.convolve มากเมื่อ k ใหญ่)"""
    c = np.concatenate([[0.0], np.cumsum(np.pad(x, (k // 2, k - k // 2 - 1), mode="edge"))])
    return (c[k:] - c[:-k]) / k


def segments_env(t, segs, default=0.0):
    """segs = [(เริ่ม, จบ, ค่า)] -> เส้นความดังที่ไล่ระดับนุ่ม ๆ ระหว่างช่วง"""
    g = np.full_like(t, default)
    for st, en, v in segs:
        g[(t >= st) & (t < en)] = v
    return smooth(g, int(SR * 1.2))


def make_music(cfg, path):
    t = np.arange(int(TOTAL * SR)) / SR
    rng = np.random.default_rng(7)
    major = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
    minor = [[220.0, 261.63, 329.63], [146.83, 174.61, 220.0], [164.81, 207.65, 246.94], [220.0, 261.63, 329.63]]
    minor_from, major_from = cfg.get("minor_from", 999), cfg.get("major_from", 999)
    pad = np.zeros_like(t)
    seg = 5.0
    for k in range(int(TOTAL / seg)):
        st = k * seg
        chords = minor if minor_from <= st < major_from else major
        en = min(st + seg + 1.5, TOTAL)
        m = (t >= st) & (t < en)
        tt = t[m] - st
        e = np.minimum(tt / 1.5, 1) * np.minimum((en - st - tt) / 1.5, 1)
        for j, fr in enumerate(chords[k % 4]):
            pad[m] += e * (np.sin(2 * np.pi * fr * tt) + 0.3 * np.sin(2 * np.pi * fr * 2.003 * tt)) * (0.5 if j else 0.7)
    pad = pad / np.max(np.abs(pad)) * 0.10 * segments_env(t, cfg["music"])

    def norm(x):
        return x / (np.max(np.abs(x)) + 1e-9)

    layers = [pad]
    if cfg.get("pluck"):  # พิณเปิดตอน
        pl = np.zeros_like(t)
        for k, fr in enumerate([440, 523.25, 659.25, 587.33, 523.25, 440, 392, 440]):
            st = 1.0 + k * 1.1
            m = (t >= st) & (t < st + 1.6)
            tt = t[m] - st
            pl[m] += np.exp(-tt * 3.5) * (np.sin(2 * np.pi * fr * tt) + 0.4 * np.sin(2 * np.pi * fr * 2 * tt))
        layers.append(0.08 * norm(pl))
    dr = np.zeros_like(t)
    for a, b in cfg.get("drum", []):
        for bt in np.arange(a, b, 0.5):
            m = (t >= bt) & (t < bt + 0.25)
            tt = t[m] - bt
            dr[m] += np.exp(-tt * 18) * np.sin(2 * np.pi * (90 - 40 * tt) * tt)
    layers.append(0.12 * norm(dr))
    be = np.zeros_like(t)
    tones = [2637, 3136, 2637, 3520, 1568, 1760, 2093, 1975]
    for k, bt in enumerate(cfg.get("bells", [])):
        m = (t >= bt) & (t < bt + 2.5)
        tt = t[m] - bt
        be[m] += np.exp(-tt * 2.0) * np.sin(2 * np.pi * tones[k % len(tones)] * tt)
    layers.append(0.05 * norm(be))
    noise = rng.standard_normal(len(t))
    for a, b in cfg.get("wind", []):
        w = np.convolve(noise, np.ones(200) / 200, mode="same")
        w *= ((t >= a) & (t < b)) * np.sin(np.pi * np.clip((t - a) / (b - a), 0, 1))
        layers.append(0.05 * norm(w))
    for a, b in cfg.get("crickets", []):  # จิ้งหรีดหลายตัว: แต่ละตัวร้องเป็นชุดสั้น ๆ คนละระดับเสียง คนละจังหวะ
        cr = np.zeros_like(t)
        for k in range(6):
            fr = rng.uniform(3800, 5200)
            bt = a + rng.uniform(0, 1.5)
            while bt < b - 0.5:
                for p in range(int(rng.integers(3, 6))):  # ชุดละ 3-5 จังหวะ
                    st = bt + p * 0.055
                    m = (t >= st) & (t < st + 0.04)
                    tt = t[m] - st
                    cr[m] += (np.sin(2 * np.pi * fr * tt) + 0.3 * np.sin(2 * np.pi * fr * 2 * tt)) * \
                        np.sin(np.pi * tt / 0.04) * rng.uniform(0.4, 1.0) * (0.5 + 0.5 * (k % 2))
                bt += rng.uniform(0.6, 1.6)
        cr = np.convolve(cr, np.ones(3) / 3, mode="same")
        layers.append(0.025 * norm(cr) * np.minimum(np.clip((t - a) / 2, 0, 1), np.clip((b - t) / 2, 0, 1)))
    for st in cfg.get("page_flips", []):  # เสียงพลิกกระดาษ: เสียงซ่าสั้นที่กวาดความถี่ลง
        m = (t >= st) & (t < st + 0.45)
        tt = t[m] - st
        nz = noise[m] - np.convolve(noise[m], np.ones(6) / 6, mode="same")  # ตัดเสียงทุ้มออก ให้ใส ๆ แบบกระดาษ
        pf = np.zeros_like(t)
        pf[m] = nz * np.sin(np.pi * np.clip(tt / 0.45, 0, 1)) ** 2 * (1 + 0.6 * np.sin(2 * np.pi * 14 * tt))
        layers.append(0.10 * norm(pf))
    for st in cfg.get("shatter", []):  # กระดิ่งแก้วแตก: เสียงแก้วกระทบเล็ก ๆ หลายสิบเสียงกระจายออก
        sh = np.zeros_like(t)
        for k in range(40):
            bt = st + rng.exponential(0.35)
            fr = rng.uniform(3000, 7500)
            m = (t >= bt) & (t < bt + 0.6)
            tt = t[m] - bt
            sh[m] += np.exp(-tt * rng.uniform(8, 20)) * np.sin(2 * np.pi * fr * tt) * rng.uniform(0.3, 1)
        layers.append(0.06 * norm(sh))
    for a, b in cfg.get("birds", []):  # นกร้องยามเช้า
        bd = np.zeros_like(t)
        for bt in np.arange(a + 0.7, b, 2.3):
            m = (t >= bt) & (t < bt + 0.35)
            tt = t[m] - bt
            bd[m] += np.sin(2 * np.pi * (2800 + 1400 * np.sin(2 * np.pi * 9 * tt)) * tt) * np.exp(-tt * 8)
        layers.append(0.03 * norm(bd))
    for a, b in cfg.get("footsteps", []):  # ฝีเท้าบนใบไม้แห้ง
        fs = np.zeros_like(t)
        for bt in np.arange(a + 0.5, b, 0.6):
            m = (t >= bt) & (t < bt + 0.12)
            fs[m] += noise[m] * np.exp(-(t[m] - bt) * 30)
        layers.append(0.06 * norm(fs))
    if cfg.get("water"):
        water = np.convolve(rng.standard_normal(len(t)), np.ones(40) / 40, mode="same")
        segs = cfg["water"]
        wsegs = [(st, segs[k + 1][0] if k + 1 < len(segs) else TOTAL, v) for k, (st, v) in enumerate(segs)]
        layers.append(0.05 * norm(water) * segments_env(t, wsegs))
    mix = sum(layers) * np.minimum(t / 2, 1) * np.minimum((TOTAL - t) / 4, 1)
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


AUDIO = os.path.join(ROOT, "audio")  # ดนตรีและเสียงประกอบจาก ElevenLabs (music_*.mp3, sfx_*.mp3)


def load_audio(name):
    """อ่าน mp3 เป็นอาร์เรย์โมโน 44.1 kHz"""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(AUDIO, name + ".mp3"),
                          "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float64) / 32768


def rms_to(x, db, peak=0.3):
    """ปรับความดังเฉลี่ย (RMS เฉพาะช่วงที่มีเสียง) ให้เท่ากับ db dBFS แต่ยอดคลื่นไม่เกิน peak"""
    act = x[np.abs(x) > 1e-3]
    r = np.sqrt(np.mean(act ** 2)) if len(act) else 1
    x = x * (10 ** (db / 20) / r)
    return x * min(1.0, peak / (np.max(np.abs(x)) + 1e-9))


def even_out(x, win=0.3, max_boost_db=18):
    """เกลี่ยความดังให้สม่ำเสมอ: ช่วงที่เบายกขึ้น (ไม่เกิน max_boost_db) ช่วงที่ดังคงเดิม"""
    env = np.sqrt(smooth(x ** 2, int(SR * win))) + 1e-6
    target = np.percentile(env, 90)
    return x * np.clip(target / env, 0, 10 ** (max_boost_db / 20))


def lay(dst, src, st, length=None, fade=0.4):
    """วางเสียง src ลงใน dst ที่วินาที st ถ้า length ยาวกว่าเสียงจะวนซ้ำแบบเฟดต่อกัน"""
    n = int((length or len(src) / SR) * SR)
    if n > len(src):  # วนซ้ำ ซ้อนกัน 1 วินาทีให้รอยต่อไม่สะดุด
        xf = SR
        ramp = np.linspace(0, 1, xf)
        out = src.copy()
        while len(out) < n:
            out = np.concatenate([out[:-xf], out[-xf:] * (1 - ramp) + src[:xf] * ramp, src[xf:]])
        src = out
    seg = src[:n].copy()
    f = min(int(fade * SR), n // 2)
    if f:
        seg[:f] *= np.linspace(0, 1, f)
        seg[-f:] *= np.linspace(1, 0, f)
    a = int(st * SR)
    b = min(a + n, len(dst))
    dst[a:b] += seg[:b - a]


def make_music_real(cfg, path, vo, stems=None):
    """ดนตรีจริง + เสียงบรรยากาศ + เสียงประกอบ ลดดนตรีลงตอนตัวละครพูด"""
    t = np.arange(int(TOTAL * SR)) / SR
    music = rms_to(load_audio("music_" + cfg["track"]), -25, peak=0.5)
    mus = np.zeros_like(t)
    lay(mus, music, 0, TOTAL, fade=0.05)
    talk = np.zeros_like(t)
    for n, st, *_ in vo:
        talk[(t >= st - 0.3) & (t < st + duration(f"{VOICE}/{n}.mp3") + 0.3)] = 1
    talk = smooth(talk, int(SR * 0.4))
    env = segments_env(t, cfg["music"])
    # ตอนตัวละครพูด ดนตรีเหลือ 45% และไม่ดังเกินระดับปกติ แม้ช่วงที่ดนตรีโหมขึ้น
    mix = mus * (env * (1 - talk) + np.minimum(env, 1.0) * 0.45 * talk)
    duck = 1 - 0.55 * talk
    amb = np.zeros_like(t)
    if cfg.get("water"):
        segs = cfg["water"]
        wsegs = [(st, segs[i + 1][0] if i + 1 < len(segs) else TOTAL, v) for i, (st, v) in enumerate(segs)]
        w = np.zeros_like(t)
        lay(w, rms_to(load_audio("sfx_waterfall"), -33), 0, TOTAL)
        amb += w * segments_env(t, wsegs)
    beds = [("birds", "sfx_forest_dawn", -36), ("crickets", "sfx_forest_night", -34),
            ("wind", "sfx_wind", -33), ("footsteps", "sfx_footsteps", -30)]
    for key, name, db in beds:
        for a, b in cfg.get(key, []):
            lay(amb, rms_to(load_audio(name), db), a, b - a, fade=1.5)
    key_hits = {"book_drop", "glass_shatter", "bloom"}  # จังหวะสำคัญของเรื่อง: ลดดนตรีลงสั้น ๆ ให้เสียงนี้ชัด
    for name, st, g, ln in cfg.get("sfx", []):
        if name.startswith("forest"):
            lay(amb, rms_to(load_audio("sfx_" + name), -36) * g, st, ln, fade=1.5)
            continue
        if name in key_hits:
            dip = np.ones_like(t)
            dip[(t >= st - 0.4) & (t < st + min(ln, 2.5))] = 0.5
            mix *= smooth(dip, int(SR * 0.15))
        # ความดังอิงดนตรีตรงจุดนั้น: เสียงสั้นดังกว่าดนตรี 8 dB เสียงยาว (กระดิ่ง พลิกกระดาษ วิ่ง) ดังกว่า 3 dB
        a, b = int(max(st - 0.5, 0) * SR), int(min(st + 1.5, TOTAL) * SR)
        bed = max(np.sqrt(np.mean(mix[a:b] ** 2)), 10 ** (-40 / 20))
        lift = 8 if ln <= 6 else 3
        x = load_audio("sfx_" + name)
        if name == "running":  # ไฟล์นี้ดังแค่วินาทีที่ 3-4 ที่เหลือเบามาก
            x = even_out(x)
        x = rms_to(x, 20 * np.log10(bed) + lift, peak=0.7) * g
        lay(amb, x, st, ln, fade=1.5 if ln > 6 else 0.05)
    amb = amb * np.where(duck < 1, 0.8, 1.0)
    fade = np.minimum(t / 2, 1) * np.minimum((TOTAL - t) / 4, 1)
    tracks = {path: (mix + amb) * fade}
    if stems:  # แยกดนตรีกับเสียงประกอบเป็นคนละไฟล์
        tracks[stems[0]], tracks[stems[1]] = mix * fade, amb * fade
    for out, x in tracks.items():
        pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
        with wave.open(out, "w") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def export_stems(ep):
    """แยกไฟล์สำหรับตัดต่อเอง (เช่นใน CapCut) -> series/capcut/epN/
    วิดีโอไม่มีเสียงและไม่มีซับ, เสียงพูด, ดนตรี, เสียงประกอบ และไฟล์ซับ .srt
    ทุกไฟล์ยาว 120 วินาที เริ่มที่ 0 วางเรียงกันในไทม์ไลน์ได้เลย ความดังปรับเท่ากับในคลิปเต็ม"""
    cfg = EPISODES[ep]
    work = f"{WORK_BASE}/ep{ep}"
    out = os.path.join(ROOT, "capcut", f"ep{ep}")
    os.makedirs(out, exist_ok=True)
    vo = place_voices(cfg)
    make_music_real(cfg, f"{work}/bed.wav", vo, stems=(f"{work}/music_only.wav", f"{work}/sfx_only.wav"))
    inputs, filt = [], []
    for i, (n, st, _, _) in enumerate(vo):
        inputs += ["-i", f"{VOICE}/{n}.mp3"]
        echo = "" if n in NARRATION else "aecho=0.8:0.5:60:0.12,"
        filt.append(f"[{i}:a]aresample=44100,loudnorm=I=-19:TP=-2:LRA=7,aresample=44100,{echo}"
                    f"adelay={int(st*1000)}:all=1[v{i}]")
    filt.append("".join(f"[v{i}]" for i in range(len(vo))) +
                f"amix=inputs={len(vo)}:normalize=0,apad=whole_dur={TOTAL}[a]")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[a]",
         "-t", str(TOTAL), f"{work}/voice_only.wav"])
    # คลิปเต็มผ่าน loudnorm ทั้งก้อน หาค่าที่ขยายไปแล้วใช้ค่าเดียวกันกับทุกไฟล์ เพื่อให้รวมกันแล้วดังเท่าเดิม
    info = subprocess.run(["ffmpeg", "-i", f"{work}/audio.wav", "-af", "ebur128", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    gain = -16 - float(info.rsplit("I:", 1)[1].split()[0])
    names = {"voice_only": "2_เสียงพูด", "music_only": "3_ดนตรี", "sfx_only": "4_เสียงประกอบ"}
    for src, name in names.items():
        run(["ffmpeg", "-y", "-i", f"{work}/{src}.wav", "-af", f"volume={gain:.2f}dB,alimiter=limit=0.95",
             "-ac", "2", "-c:a", "libmp3lame", "-b:a", "256k", f"{out}/ep{ep}_{name}.mp3"])
    run(["ffmpeg", "-y", "-i", f"{work}/video.mp4", "-an", "-c", "copy", "-movflags", "+faststart",
         f"{out}/ep{ep}_1_วิดีโอไม่มีเสียง.mp4"])
    with open(f"{out}/ep{ep}_5_ซับ.srt", "w", encoding="utf-8") as f:
        for k, (n, st, who, line) in enumerate(vo, 1):
            en = st + duration(f"{VOICE}/{n}.mp3") + 0.4
            srt = lambda x: f"{int(x//3600):02d}:{int(x%3600//60):02d}:{int(x%60):02d},{int(x*1000)%1000:03d}"
            f.write(f"{k}\n{srt(st)} --> {srt(en)}\n{who}: {line}\n\n")
    print("done", out)


def place_voices(cfg):
    """คืน [(ไฟล์, เวลาเริ่ม, ผู้พูด, ซับ)] ประโยคแรกของช็อตเริ่มที่ +2.5 วินาที ถ้าช็อตมีสองประโยคเริ่มที่ +1.0"""
    out, by_shot = [], {}
    for v in cfg["vo"]:
        by_shot.setdefault(v[1], []).append(v)
    for sh, lines in by_shot.items():
        base = (sh - 1) * SHOT
        total = sum(duration(f"{VOICE}/{n}.mp3") for n, *_ in lines) + 0.6 * (len(lines) - 1)
        st = base + (2.5 if len(lines) == 1 else 1.0)
        st = min(st, base + SHOT - 0.5 - total)  # ประโยคยาวให้จบในช็อตของตัวเอง
        for n, _, who, line in lines:
            out.append((n, st, who, line))
            st += duration(f"{VOICE}/{n}.mp3") + 0.6
    return sorted(out, key=lambda x: x[1])


def ts(s):
    return f"{int(s//3600)}:{int(s%3600//60):02d}:{s%60:05.2f}"


def make_subs(ep, cfg, vo, path):
    ass = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Kinnari,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,2.2,1.5,2,60,60,48,1
Style: Title,Kinnari,84,&H0060C8F0,&H00FFFFFF,&H00102030,&H96000000,1,0,0,0,100,100,2,0,1,3.5,2.5,5,40,40,40,1
Style: Ep,Kinnari,40,&H00E6F0F8,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,1,0,1,2,1.5,5,40,40,40,1
Style: Card,Kinnari,58,&H00E6F0F8,&H00FFFFFF,&H00102030,&H00000000,1,0,0,0,100,100,3,0,1,2,0,5,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    a, b = cfg.get("title_at", (1.5, 8.0))
    tx, ty = cfg.get("title_pos", (640, 320))  # ย้ายชื่อเรื่องได้ต่อตอน ถ้าตรงกลางทับตัวละคร
    ass += f"Dialogue: 0,{ts(a)},{ts(b)},Title,,0,0,0,,{{\\fad(1000,800)\\pos({tx},{ty})}}ใต้น้ำตกจันทร์เพ็ญ\n"
    ass += f"Dialogue: 0,{ts(a+1)},{ts(b)},Ep,,0,0,0,,{{\\fad(1000,800)\\pos({tx},{ty+100})}}ตอนที่ {ep}  ·  {cfg['name']}\n"
    for text, st, en in cfg.get("cards", []):
        ass += f"Dialogue: 0,{ts(st)},{ts(en)},Card,,0,0,0,,{{\\fad(700,700)\\pos(640,110)}}{text}\n"
    for n, st, who, line in vo:
        ass += (f"Dialogue: 0,{ts(st)},{ts(st + duration(f'{VOICE}/{n}.mp3') + 0.4)},Sub,,0,0,0,,{{\\fad(250,250)}}"
                f"{{\\c&H0090D8F8&}}{who}:{{\\c&H00FFFFFF&}} {line}\n")
    if "ending" in cfg:
        t1, t2 = cfg["ending"]
        ass += f"Dialogue: 0,{ts(111.5)},{ts(119.6)},Title,,0,0,0,,{{\\fad(1500,1200)\\pos(640,330)}}{t1}\n"
        ass += f"Dialogue: 0,{ts(113.0)},{ts(119.6)},Ep,,0,0,0,,{{\\fad(1200,1200)\\pos(640,430)}}{t2}\n"
    else:
        ass += f"Dialogue: 0,{ts(114.0)},{ts(119.5)},Ep,,0,0,0,,{{\\fad(800,800)\\pos(640,640)}}ติดตามตอนต่อไป...\n"
    open(path, "w", encoding="utf-8").write(ass)


def build(ep):
    cfg = EPISODES[ep]
    work = f"{WORK_BASE}/ep{ep}"
    os.makedirs(work, exist_ok=True)
    with ThreadPoolExecutor(os.cpu_count() or 2) as ex:
        used = list(ex.map(lambda i: make_shot(ep, i, work), range(1, N + 1)))
    print(f"ตอน {ep}: " + " ".join(f"{i}={u}" for i, u in enumerate(used, 1)))
    with open(f"{work}/list.txt", "w") as f:
        f.writelines(f"file 's{i:02d}.mp4'\n" for i in range(1, N + 1))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{work}/list.txt", "-c", "copy", f"{work}/video.mp4"])
    vo = place_voices(cfg)
    if os.path.exists(os.path.join(AUDIO, f"music_{cfg['track']}.mp3")):
        make_music_real(cfg, f"{work}/music.wav", vo)
    else:  # ยังไม่มีไฟล์เสียงจริง ใช้เสียงสังเคราะห์แทน
        make_music(cfg, f"{work}/music.wav")
    inputs, filt = ["-i", f"{work}/music.wav"], []
    for i, (n, st, _, _) in enumerate(vo, 1):
        inputs += ["-i", f"{VOICE}/{n}.mp3"]
        # ปรับทุกประโยคให้ดังเท่ากัน (-19 LUFS) บทสนทนาใส่ก้องเบา ๆ ให้เข้ากับป่า ส่วนวอยซ์โอเวอร์ไม่ใส่
        echo = "" if n in NARRATION else "aecho=0.8:0.5:60:0.12,"
        filt.append(f"[{i}:a]aresample=44100,loudnorm=I=-19:TP=-2:LRA=7,aresample=44100,{echo}"
                    f"adelay={int(st*1000)}:all=1[v{i}]")
    filt.append("[0:a]" + "".join(f"[v{i}]" for i in range(1, len(vo) + 1)) +
                f"amix=inputs={len(vo)+1}:normalize=0,alimiter=limit=0.9[a]")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[a]",
         "-t", str(TOTAL), "-ac", "2", f"{work}/audio.wav"])
    make_subs(ep, cfg, vo, f"{work}/subs.ass")
    out = os.path.join(ROOT, f"ep{ep}_full.mp4")
    run(["ffmpeg", "-y", "-i", f"{work}/video.mp4", "-i", f"{work}/audio.wav",
         "-vf", f"ass={work}/subs.ass", "-map", "0:v", "-map", "1:a",
         "-c:v", "libx264", "-crf", "20", "-preset", "medium",
         "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
         "-shortest", "-movflags", "+faststart", out])
    print("done", out)


def join():
    os.makedirs(WORK_BASE, exist_ok=True)
    lst = f"{WORK_BASE}/series.txt"
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.join(ROOT, f'ep{e}_full.mp4')}'\n" for e in range(1, 6))
    out = os.path.join(ROOT, "full_series.mp4")
    # เข้ารหัสใหม่ให้ไฟล์เล็กลง (GitHub รับไฟล์ไม่เกิน 100 MB)
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264", "-crf", "25",
         "-preset", "slow", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out])
    print("done", out)


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    if arg == "stems":
        for e in range(1, 6):
            export_stems(e)
    elif arg == "join":
        join()
    elif arg == "all":
        for e in range(1, 6):
            build(e)
        join()
    else:
        build(int(arg))
