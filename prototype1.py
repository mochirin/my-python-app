import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from moviepy.editor import ImageClip, concatenate_videoclips, AudioFileClip, VideoFileClip, CompositeVideoClip
from moviepy.config import change_settings
import requests
import random
import numpy as np
import os
import uuid
import subprocess
import time
from datetime import datetime

# ─── 設定 ───
change_settings({
    "FFMPEG_BINARY": r"C:\Temp\ffmpeg\ffmpeg-8.0-essentials_build\bin\ffmpeg.exe"
})
VOICEVOX_URL = "http://127.0.0.1:50021"
VOICEVOX_PATH = r"C:\Users\flere\AppData\Local\Programs\VOICEVOX\VOICEVOX.exe"

FONT_PATH = r"C:\Users\flere\Downloads\k-font\keifont.ttf"
FIXED_BACKGROUND_PATH = r"C:\Users\flere\Downloads\frieren.mp4"
OUTPUT_DIR = r"C:\Temp\fem"

# ─── VOICEVOX ───
def ensure_voicevox_running():
    try:
        result = subprocess.check_output("tasklist", shell=True).decode("cp932", errors="ignore")
        if "VOICEVOX.exe" in result: return
    except: pass
    subprocess.Popen([VOICEVOX_PATH], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(5)

def estimate_voice_duration(text):
    if not text.strip(): return 0.0
    ensure_voicevox_running()
    try:
        q = requests.post(f"{VOICEVOX_URL}/audio_query", params={"text": text, "speaker": 3}).json()
        audio = requests.post(f"{VOICEVOX_URL}/synthesis", params={"speaker": 3}, json=q).content
        p = os.path.join("C:\\Temp", f"calc_{uuid.uuid4()}.wav")
        with open(p, "wb") as f: f.write(audio)
        d = AudioFileClip(p).duration
        os.remove(p)
        return d
    except: return 2.0

# ─── テキスト描画補助 ───
def wrap_text_by_pixel(text, font, max_width):
    final_lines = []
    for paragraph in text.split("\n"):
        current_line = ""
        for char in paragraph:
            test_line = current_line + char
            if (font.getbbox(test_line)[2] - font.getbbox(test_line)[0]) <= max_width:
                current_line = test_line
            else:
                if current_line: final_lines.append(current_line)
                current_line = char
        if current_line: final_lines.append(current_line)
    return final_lines

def fit_text_to_band(text, font_path, max_width, max_height, initial_font_size):
    try: font = ImageFont.truetype(font_path, initial_font_size)
    except: font = ImageFont.load_default()
    if "\n" not in text:
        if (font.getbbox(text)[2] - font.getbbox(text)[0]) <= max_width: initial_font_size *= 2 
    size = initial_font_size
    while size >= 6:
        try: font = ImageFont.truetype(font_path, size)
        except: font = ImageFont.load_default()
        lines = wrap_text_by_pixel(text, font, max_width)
        h_list = [font.getbbox(l)[3] - font.getbbox(l)[1] for l in lines]
        spacing = max(1, int(size * 0.15))
        if (sum(h_list) + spacing * (len(lines)-1)) <= max_height:
            return lines, font, h_list, spacing
        size -= 2
    return lines, font, h_list, spacing

# ─── メイン描画 ───
def draw_upper_title(draw, text, b_top, b_bottom, width, font_path):
    m_w, m_h = int(width * 0.9), int((b_bottom - b_top) * 0.8)
    lines, font, h_list, spacing = fit_text_to_band(text, font_path, m_w, m_h, int(m_h * 0.45))
    y = b_top + (b_bottom - b_top - (sum(h_list) + spacing*(len(lines)-1))) // 2
    for line, lh in zip(lines, h_list):
        tx = (width - (font.getbbox(line)[2]-font.getbbox(line)[0]))/2
        for dx in range(-5, 6):
            for dy in range(-5, 6): draw.text((tx+dx, y+dy), line, font=font, fill="white")
        draw.text((tx, y), line, font=font, fill=(255, 0, 0))
        y += lh + spacing

def draw_lower_text(draw, text, b_top, b_bottom, width, font_path, is_gradient, base_img):
    if not text.strip(): return
    m_w, m_h = int(width * 0.9), int((b_bottom - b_top) * 0.8)
    lines, font, h_list, spacing = fit_text_to_band(text, font_path, m_w, m_h, int(m_h * 0.4))
    y = b_top + (b_bottom - b_top - (sum(h_list) + spacing*(len(lines)-1))) // 2
    v_colors = [(0,0,0), (0,0,255), (0,128,0), (139,0,0), (75,0,130), (255,69,0)]
    color = random.choice(v_colors)

    if is_gradient:
        glow = Image.new("RGBA", base_img.size, (0,0,0,0))
        g_draw = ImageDraw.Draw(glow)
        gy = y
        for line, lh in zip(lines, h_list):
            tx = (width-(font.getbbox(line)[2]-font.getbbox(line)[0]))/2
            for dx in range(-12, 13):
                for dy in range(-12, 13): g_draw.text((tx+dx, gy+dy), line, font=font, fill=(255,20,147,255))
            gy += lh + spacing
        base_img.paste(glow.filter(ImageFilter.GaussianBlur(10)), (0,0), glow.filter(ImageFilter.GaussianBlur(10)))

    for line, lh in zip(lines, h_list):
        tw, tx = font.getbbox(line)[2]-font.getbbox(line)[0], (width-(font.getbbox(line)[2]-font.getbbox(line)[0]))/2
        for dx in range(-5, 6):
            for dy in range(-5, 6): draw.text((tx+dx, y+dy), line, font=font, fill="white")
        if is_gradient:
            pad = 20
            mask = Image.new("L", (int(tw+pad*2), int(lh+pad*2)), 0)
            ImageDraw.Draw(mask).text((pad, pad), line, font=font, fill=255)
            grad = Image.new("RGBA", mask.size)
            for iy in range(mask.size[1]):
                ratio = 1.0 - max(0.0, min(1.0, (iy-pad)/float(lh) if lh>0 else 1))
                c = (int(255*ratio), int(105*ratio), int(180*ratio), 255)
                for ix in range(mask.size[0]): grad.putpixel((ix, iy), c)
            base_img.paste(grad, (int(tx-pad), int(y-pad)), mask)
        else:
            draw.text((tx, y), line, font=font, fill=color)
        y += lh + spacing

def create_overlay(width, height, title, text, img_p, is_grad):
    ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)
    t_t, t_b, b_t, b_b = int(height*0.02), int(height*0.15), int(height*0.70), int(height*0.88)
    draw.rectangle([(0, t_t), (width, t_b)], fill=(0,0,0,255))
    draw.rectangle([(0, b_t), (width, b_b)], fill=(255,255,255,180))
    draw_upper_title(draw, title, t_t, t_b, width, FONT_PATH)
    draw_lower_text(draw, text, b_t, b_b, width, FONT_PATH, is_grad, ov)
    if img_p and os.path.exists(img_p):
        img = Image.open(img_p).convert("RGBA")
        sc = min(width/img.size[0], (b_t-t_b-20)/img.size[1])
        img = img.resize((int(img.size[0]*sc), int(img.size[1]*sc)), Image.LANCZOS)
        ov.paste(img, ((width-img.size[0])//2, t_b+10+(b_t-t_b-20-img.size[1])//2), img)
    return ov

# ─── 動画生成 ───
def generate_video(title, contents, raw_images):
    clips, v_files, last_img = [], [], None
    bg = VideoFileClip(FIXED_BACKGROUND_PATH).without_audio()
    curr_bg = 0
    
    # 画像の引き継ぎリストを作成
    processed_images = []
    current_img = None
    for p in raw_images:
        if p and p.strip(): current_img = p
        processed_images.append(current_img)

    # タスク：[タイトル読み上げ] + [コンテンツ読み上げ...]
    tasks = [title] + contents
    for idx, txt in enumerate(tasks):
        v_p = os.path.join("C:\\Temp", f"{uuid.uuid4()}.wav")
        ensure_voicevox_running()
        q = requests.post(f"{VOICEVOX_URL}/audio_query", params={"text": txt, "speaker": 3}).json()
        with open(v_p, "wb") as f: f.write(requests.post(f"{VOICEVOX_URL}/synthesis", params={"speaker":3}, json=q).content)
        v_files.append(v_p); audio = AudioFileClip(v_p); dur = audio.duration
        
        bg_seg = bg.subclip(curr_bg, min(curr_bg+dur, bg.duration)); curr_bg = (curr_bg+dur)%bg.duration

        # ★ 修正ポイント
        # idx=0(タイトル読み上げ中)は、下の帯にcontents[0]を先行表示する。
        # idx>=1(コンテンツ読み上げ中)は、そのまま自分自身を表示。
        if idx == 0:
            lower_txt = contents[0] if contents else ""
            img_to_show = processed_images[1] if len(processed_images) > 1 else processed_images[0]
            is_grad = True # タイトル読み上げ中も下の文字はグラデーション対象
        else:
            lower_txt = txt
            img_to_show = processed_images[idx]
            is_grad = (idx == 1)

        pil = create_overlay(bg.w, bg.h, title, lower_txt, img_to_show, is_grad)
        img_np = np.array(pil)
        clip = ImageClip(img_np[:,:,:3]).set_duration(dur).set_mask(ImageClip(img_np[:,:,3]/255.0, ismask=True))
        clips.append(CompositeVideoClip([bg_seg, clip]).set_audio(audio))
        
    final = concatenate_videoclips(clips)
    out = os.path.join(OUTPUT_DIR, f"{datetime.now().strftime('%H%M%S')}_shorts.mp4")
    final.write_videofile(out, fps=24, codec="libx264", audio_codec="aac", preset="ultrafast")
    bg.close()
    for f in v_files: 
        try: os.remove(f)
        except: pass

class PanelApp:
    def __init__(self, root):
        self.root = root; self.root.title("動画パネル入力")
        self.texts, self.image_labels, self.image_paths = [], [], ["" for _ in range(30)]
        top = tk.Frame(root); top.pack(pady=10)
        self.c_label = tk.Label(top, text="時間: 0.0s", font=("Meiryo", 12, "bold"), fg="blue"); self.c_label.pack(side=tk.LEFT, padx=10)
        tk.Button(top, text="タイマー更新", command=self.update_timer).pack(side=tk.LEFT, padx=5)
        tk.Button(top, text="動画生成", command=self.submit, bg="orange", font=("Meiryo", 10, "bold")).pack(side=tk.LEFT, padx=5)
        canvas = tk.Canvas(root); scrollbar = tk.Scrollbar(root, orient="vertical", command=canvas.yview)
        self.sf = tk.Frame(canvas); self.sf.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0), window=self.sf, anchor="nw"); canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")
        for i in range(30):
            f = tk.Frame(self.sf, bd=2, relief="groove", padx=5, pady=5); f.grid(row=i//5, column=i%5, padx=5, pady=5)
            tk.Label(f, text=f"P{i+1}" + (" (TITLE)" if i==0 else ""), fg="red" if i==0 else "black").pack()
            t = tk.Text(f, width=20, height=3, font=("Meiryo", 9)); t.pack(); self.texts.append(t)
            bf = tk.Frame(f); bf.pack()
            tk.Button(bf, text="画像", command=lambda idx=i: self.sel_img(idx), font=("Meiryo", 8)).pack(side=tk.LEFT)
            tk.Button(bf, text="消", command=lambda idx=i: self.del_img(idx), fg="red", font=("Meiryo", 8)).pack(side=tk.LEFT)
            l = tk.Label(f, text="無", fg="gray", font=("Meiryo", 8)); l.pack(); self.image_labels.append(l)

    def sel_img(self, idx):
        p = filedialog.askopenfilename()
        if p: self.image_paths[idx] = p; self.image_labels[idx].config(text=os.path.basename(p)[:8], fg="black")

    def del_img(self, idx):
        self.image_paths[idx] = ""; self.image_labels[idx].config(text="無", fg="gray")

    def update_timer(self):
        active_txts = [t.get("1.0", "end-1c").strip() for t in self.texts if t.get("1.0", "end-1c").strip()]
        total = sum([estimate_voice_duration(txt) for txt in active_txts])
        self.c_label.config(text=f"時間: {round(total, 2)}s")

    def submit(self):
        all_txts = [t.get("1.0", "end-1c").strip() for t in self.texts]
        active = [t for t in all_txts if t]
        if len(active) >= 2:
            title = active[0]
            contents = active[1:]
            # 画像パスは入力されたパネル全分送る
            generate_video(title, contents, self.image_paths)

if __name__ == "__main__":
    root = tk.Tk(); app = PanelApp(root); root.mainloop()