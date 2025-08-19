import os
import sys
import math
import random
import shutil
import tempfile
import subprocess
from pathlib import Path

import requests
import numpy as np
import librosa
import xml.etree.ElementTree as ET

API_BASE = "https://api.animethemes.moe/anime"
SR = 22050
HOP = 4096
CHROMA = "cqt"
OP_HOP = 2048  # finer resolution for OP alignment

# --------- helpers ---------
def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(cmd)}\n{p.stderr}")
    return p.stdout

def ffprobe_duration(path):
    out = run(["ffprobe","-v","error","-show_entries","format=duration",
               "-of","default=nk=1:nw=1", str(path)])
    return float(out.strip())

def extract_wav(src, dst, sr=SR):
    run(["ffmpeg","-y","-i", str(src), "-vn", "-ac","1","-ar", str(sr), str(dst)])

def fetch_anime_with_videos(slug):
    url = f"{API_BASE}/{slug}?include=animethemes.animethemeentries.videos"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.json().get("anime", {})

def pick_theme_video_url(anime, theme_type):
    for theme in anime.get("animethemes", []):
        if theme.get("type", "").upper() != theme_type.upper():
            continue
        for entry in theme.get("animethemeentries", []) or []:
            vids = entry.get("videos", []) or []
            def vid_key(v):
                nc = v.get("nc", False)
                res = v.get("resolution") or 0
                try: res = int(res)
                except: res = 0
                return (not nc, -res)
            vids_sorted = sorted(vids, key=vid_key)
            for v in vids_sorted:
                link = v.get("link")
                if link:
                    return link
    return None

def download_file(url, dst_path):
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(dst_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1<<20):
                if chunk:
                    f.write(chunk)

def load_chroma(wav_path, sr=SR, hop=HOP, chroma=CHROMA):
    y, sr = librosa.load(wav_path, sr=sr, mono=True)
    if chroma == "cqt":
        C = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop, n_chroma=12)
    else:
        C = librosa.feature.chroma_stft(y=y, sr=sr, hop_length=hop, n_chroma=12)
    C += 1e-9
    C /= np.linalg.norm(C, axis=0, keepdims=True)
    return C, sr

def diagonal_window_similarity(T, E):
    M = T.shape[1]
    N = E.shape[1]
    if M > N:
        return np.array([]), None
    S = T.T @ E
    sims = np.empty(N - M + 1, dtype=np.float32)
    for j in range(N - M + 1):
        sims[j] = np.trace(S[:, j:j+M])
    best_j = int(np.argmax(sims))
    return sims, best_j

def seconds_from_frames(frames, sr=SR, hop=HOP):
    return frames * hop / sr

def sec_to_hmsn(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s_int = int(seconds % 60)
    ns = int(round((seconds - math.floor(seconds)) * 1_000_000_000))
    return f"{h:02}:{m:02}:{s_int:02}.{ns:09d}"

def add_chapter(parent_el, start_sec, title):
    atom_el = ET.SubElement(parent_el, "ChapterAtom")
    ET.SubElement(atom_el, "ChapterTimeStart").text = sec_to_hmsn(max(0.0, start_sec))
    ET.SubElement(atom_el, "ChapterUID").text = str(random.randint(10**18, 10**19 - 1))
    display_el = ET.SubElement(atom_el, "ChapterDisplay")
    ET.SubElement(display_el, "ChapterString").text = title
    ET.SubElement(display_el, "ChapterLanguage").text = "eng"
    ET.SubElement(display_el, "ChapLanguageIETF").text = "en"

# --------- chapter builder ---------
def build_mkv_xml(intro_sec, op_sec, op_len, ed_sec, ed_len, pv_after_ed, episode_len, title_hint=None):
    chapters_el = ET.Element("Chapters")
    edition_el = ET.SubElement(chapters_el, "EditionEntry")
    ET.SubElement(edition_el, "EditionUID").text = str(random.randint(10**18, 10**19 - 1))

    # --- Determine OP position ---
    op_at_start = op_sec is not None and op_sec <= 10.0
    op_at_end   = op_sec is not None and (op_sec + op_len >= episode_len - 5.0)
    op_in_middle = op_sec is not None and not (op_at_start or op_at_end)

    # --- Build chapters ---
    if op_at_start:
        add_chapter(edition_el, op_sec, "OP")
        main_start = op_sec + op_len
        add_chapter(edition_el, main_start, "Main EP")
    elif op_at_end:
        add_chapter(edition_el, 0.0, "Main EP")
        add_chapter(edition_el, op_sec, "OP")
        main_start = 0.0
    elif op_in_middle:
        add_chapter(edition_el, 0.0, "Intro")
        add_chapter(edition_el, op_sec, "OP")
        main_start = op_sec + op_len
        add_chapter(edition_el, main_start, "Main EP")
    else:
        add_chapter(edition_el, 0.0, "Intro")
        main_start = 0.0
        add_chapter(edition_el, main_start, "Main EP")

    # --- ED ---
    ed_added = False
    if not op_at_end:  # skip ED if OP is near the end
        if ed_sec is not None and ed_len is not None:
            if ed_sec >= main_start + 1.0:
                add_chapter(edition_el, ed_sec, "ED")
                ed_added = True
    else:
        if ed_sec is not None:
            print(f"⚠ Skipping ED chapter because OP is near the end (OP at {sec_to_hmsn(op_sec)})")

    # --- PV ---
    if pv_after_ed and ed_added:
        pv_sec = ed_sec + ed_len
        if episode_len is None or pv_sec < (episode_len - 1):
            add_chapter(edition_el, pv_sec, "PV")

    return chapters_el

def save_xml(root_el, filename):
    tree = ET.ElementTree(root_el)
    try:
        ET.indent(tree, space="  ", level=0)
    except Exception:
        pass
    tree.write(filename, encoding="utf-8", xml_declaration=True)

# --------- alignment ---------
def find_alignment(theme_wav, episode_wav, search_window_sec=None, hop=HOP):
    T, _ = load_chroma(theme_wav, hop=hop)
    E, _ = load_chroma(episode_wav, hop=hop)

    offset_frames = 0
    if search_window_sec is not None:
        start_f = int(round(search_window_sec[0] * SR / hop))
        end_f   = int(round(search_window_sec[1] * SR / hop))
        start_f = max(0, min(start_f, E.shape[1]-1))
        end_f   = max(start_f+1, min(end_f, E.shape[1]))
        E = E[:, start_f:end_f]
        offset_frames = start_f

    sims, best_j = diagonal_window_similarity(T, E)
    if best_j is None:
        return None, None, None, None, None

    theme_len_sec = seconds_from_frames(T.shape[1], SR, hop)
    best_frame = best_j + offset_frames
    best_sec = seconds_from_frames(best_frame, SR, hop)
    peak = float(sims[best_j]) if sims.size else None
    return best_sec, theme_len_sec, peak, sims, best_frame

def find_alignment_op(theme_wav, episode_wav, search_window_sec=None):
    return find_alignment(theme_wav, episode_wav, search_window_sec=search_window_sec, hop=OP_HOP)

# --------- episode processing ---------
def process_episode(episode_path: Path, anime_title, op_wav, ed_wav, chapters_folder: Path):
    out_xml = chapters_folder / f"{episode_path.stem}.xml"
    if out_xml.exists():
        print(f"⚠ Skipping {episode_path.name} — already has {out_xml.name}")
        return

    workdir = Path(tempfile.mkdtemp(prefix="animethemes_chapters_"))
    try:
        print(f"\nProcessing: {episode_path.name}")
        ep_wav = workdir / "episode.wav"
        extract_wav(episode_path, ep_wav)
        episode_len = ffprobe_duration(episode_path)

        op_window = (35.0, 75.0) if episode_len > 600 else None
        ed_window = (max(0.0, episode_len - 420.0), episode_len) if episode_len > 600 else None

        op_sec = op_len = None
        ed_sec = ed_len = None

        # --- OP detection ---
        if op_wav:
            if op_window:
                op_sec, op_len, op_peak, _, _ = find_alignment_op(op_wav, ep_wav, search_window_sec=op_window)
            if op_sec is None or (op_peak is not None and op_peak < 0.6):
                op_sec, op_len, op_peak, _, _ = find_alignment_op(op_wav, ep_wav, search_window_sec=None)
            if op_sec is None or (op_peak is not None and op_peak < 0.6):
                print("⚠ OP not detected (low confidence)")
                op_sec = op_len = None
            else:
                print(f"OP start: {sec_to_hmsn(op_sec)}")

        # --- ED detection ---
        if ed_wav:
            if ed_window:
                ed_sec, ed_len, ed_peak, _, _ = find_alignment(ed_wav, ep_wav, search_window_sec=ed_window)
            if ed_sec is None or (ed_peak is not None and ed_peak < 0.6):
                ed_sec, ed_len, ed_peak, _, _ = find_alignment(ed_wav, ep_wav, search_window_sec=None)
            if ed_sec is None or (ed_peak is not None and ed_peak < 0.6):
                print("⚠ ED not detected (low confidence)")
                ed_sec = ed_len = None
            else:
                print(f"ED start: {sec_to_hmsn(ed_sec)}")

        root = build_mkv_xml(
            intro_sec=0.0,
            op_sec=op_sec,
            op_len=op_len,
            ed_sec=ed_sec,
            ed_len=ed_len,
            pv_after_ed=True,
            episode_len=episode_len,
            title_hint=anime_title
        )

        save_xml(root, out_xml)
        print(f"✅ Saved chapters: {out_xml}")

    finally:
        try:
            shutil.rmtree(workdir)
        except Exception:
            pass

# --------- main ---------
def main():
    if len(sys.argv) < 2:
        print("Usage: python make_chapters.py <anime_slug>")
        sys.exit(1)

    slug = sys.argv[1]
    cwd = Path.cwd()
    chapters_folder = cwd / "chapters"
    chapters_folder.mkdir(exist_ok=True)

    mkv_files = sorted(cwd.glob("*.mkv"))
    if not mkv_files:
        print("No MKV files found in the current directory.")
        return

    workdir_global = Path(tempfile.mkdtemp(prefix="animethemes_chapters_global_"))
    try:
        anime = fetch_anime_with_videos(slug)
        anime_title = anime.get("name") or slug
        op_url = pick_theme_video_url(anime, "OP")
        ed_url = pick_theme_video_url(anime, "ED")

        if not op_url and not ed_url:
            print(f"⚠ No OP/ED videos found for {slug}. Cannot proceed.")
            return

        op_wav = ed_wav = None
        if op_url:
            op_vid = workdir_global / "op_video"
            print("Downloading OP (once)…")
            download_file(op_url, op_vid)
            op_wav = workdir_global / "op.wav"
            extract_wav(op_vid, op_wav)
        if ed_url:
            ed_vid = workdir_global / "ed_video"
            print("Downloading ED (once)…")
            download_file(ed_url, ed_vid)
            ed_wav = workdir_global / "ed.wav"
            extract_wav(ed_vid, ed_wav)

        print(f"\nFound {len(mkv_files)} MKV file(s) to process.\n")
        for idx, episode_path in enumerate(mkv_files, start=1):
            print(f"[{idx}/{len(mkv_files)}]")
            process_episode(episode_path, anime_title, op_wav, ed_wav, chapters_folder)

    finally:
        try:
            shutil.rmtree(workdir_global)
        except Exception:
            pass

if __name__ == "__main__":
    main()
