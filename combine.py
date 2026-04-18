# ============================================================
#  BizBolt — combine.py  (FIXED v2)
#  Fixes:
#    1. Drive lock → sirf ek instance chalega (no 4x runs)
#    2. YouTube uploadLimitExceeded → graceful exit
#    3. PENDING file duplicate nahi banega
#    4. Cleanup sirf successful upload ke baad
# ============================================================

import os, io, json, subprocess, shutil, random, sys, requests, atexit
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload
from googleapiclient.errors import ResumableUploadError

# ── 1. AUTH ──────────────────────────────────────────────────
def get_services():
    creds_data = json.loads(os.environ["DRIVE_CREDENTIALS"])
    token_data  = json.loads(os.environ["YOUTUBE_TOKEN"])

    creds = Credentials(
        token=token_data.get("token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri=creds_data["installed"]["token_uri"],
        client_id=creds_data["installed"]["client_id"],
        client_secret=creds_data["installed"]["client_secret"],
        scopes=[
            "https://www.googleapis.com/auth/drive",
            "https://www.googleapis.com/auth/youtube.upload"
        ]
    )
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    drive   = build("drive",   "v3", credentials=creds)
    youtube = build("youtube", "v3", credentials=creds)
    return drive, youtube

drive_service, youtube_service = get_services()
print("✅ Authenticated")

# ── 2. DRIVE HELPERS ─────────────────────────────────────────
MAIN_FOLDER_ID = "1GpGEuFxkYXYQnMFuD1qz-zBKj9NmJQbE"

def get_folder_id(name, parent_id=MAIN_FOLDER_ID):
    results = drive_service.files().list(
        q=f"name='{name}' and '{parent_id}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false",
        fields="files(id, name)"
    ).execute()
    files = results.get("files", [])
    if not files:
        raise FileNotFoundError(f"Folder not found: {name}")
    return files[0]["id"]

def list_files(folder_id):
    results = drive_service.files().list(
        q=f"'{folder_id}' in parents and trashed=false",
        fields="files(id, name)", orderBy="name"
    ).execute()
    return results.get("files", [])

def download_file(file_id, local_path):
    request = drive_service.files().get_media(fileId=file_id)
    with open(local_path, "wb") as f:
        downloader = MediaIoBaseDownload(f, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()

def download_text(file_id):
    request = drive_service.files().get_media(fileId=file_id)
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    return buf.getvalue().decode("utf-8").strip()

def delete_folder_contents(folder_id):
    files = list_files(folder_id)
    for f in files:
        drive_service.files().delete(fileId=f["id"]).execute()
        print(f"   🗑️ Deleted: {f['name']}")

# ── 3. PIPELINE LOCK (duplicate run blocker) ──────────────────
# Ye ensure karta hai ki ek waqt mein sirf ek pipeline chalegi.
# Agar N8N 4 baar trigger kare, sirf pehla chalega — baaki exit kar denge.

LOCK_FILE_NAME = "PIPELINE_RUNNING.lock"
_lock_file_id  = None   # global, atexit use karega

def _release_lock():
    """Script kisi bhi wajah se band ho — lock zaroor delete ho."""
    global _lock_file_id
    if _lock_file_id:
        try:
            drive_service.files().delete(fileId=_lock_file_id).execute()
            print("🔓 Pipeline lock released")
        except Exception:
            pass
        _lock_file_id = None

atexit.register(_release_lock)

def acquire_lock():
    global _lock_file_id

    # Check: kya lock pehle se hai?
    existing = drive_service.files().list(
        q=f"name='{LOCK_FILE_NAME}' and '{MAIN_FOLDER_ID}' in parents and trashed=false",
        fields="files(id, createdTime)"
    ).execute().get("files", [])

    if existing:
        created_at = existing[0].get("createdTime", "unknown time")
        print(f"🔒 Pipeline already running! Lock set at: {created_at}")
        print("🔴 Duplicate run detect hua — exit kar raha hun.")
        sys.exit(0)   # Graceful exit, GitHub Action fail nahi hoga

    # Lock create karo
    lock_meta = {"name": LOCK_FILE_NAME, "parents": [MAIN_FOLDER_ID]}
    lock_obj  = drive_service.files().create(body=lock_meta, fields="id").execute()
    _lock_file_id = lock_obj["id"]
    print("🔒 Pipeline lock acquired — ye run valid hai")

acquire_lock()

# ── 4. WEBHOOK HELPER ────────────────────────────────────────
def notify_webhook(status, message):
    webhook_url = os.environ.get("N8N_CLEANUP_WEBHOOK", "")
    if not webhook_url:
        return
    try:
        requests.post(webhook_url,
                      json={"status": status, "message": message},
                      timeout=10)
        print(f"   📡 Webhook notified: {status}")
    except Exception as e:
        print(f"   ⚠️ Webhook failed: {e}")

# ── 5. SETUP ─────────────────────────────────────────────────
WORK_DIR = "/tmp/combine_work"
os.makedirs(WORK_DIR, exist_ok=True)

def run(cmd, label=""):
    print(f"\n▶ {label}" if label else "")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:])
        raise RuntimeError(f"Failed: {label}")
    return result

def get_duration(path):
    r = subprocess.run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ], capture_output=True, text=True)
    return float(r.stdout.strip())

def get_resolution(path):
    r = subprocess.run([
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "csv=p=0", path
    ], capture_output=True, text=True)
    w, h = r.stdout.strip().split(",")
    return int(w), int(h)

# ── 6. DOWNLOAD ALL FILES ────────────────────────────────────
print("▶ Downloading videos...")
video_folder_id = get_folder_id("video")
video_files     = list_files(video_folder_id)

intro_file = next(f for f in video_files if f["name"] == "intro_final_video.mp4")
main_file  = next(f for f in video_files if f["name"] == "final.mp4")

intro_video = os.path.join(WORK_DIR, "intro_final_video.mp4")
main_video  = os.path.join(WORK_DIR, "final.mp4")

download_file(intro_file["id"], intro_video)
print("✅ Intro video downloaded")
download_file(main_file["id"],  main_video)
print("✅ Main video downloaded")

print("▶ Downloading scripts...")
script_folder_id = get_folder_id("script")
script_files     = list_files(script_folder_id)

intro_script_file = next(f for f in script_files if "intro" in f["name"].lower())
main_script_file  = next(f for f in script_files if "main"  in f["name"].lower())

intro_script_path = os.path.join(WORK_DIR, "intro_script.txt")
main_script_path  = os.path.join(WORK_DIR, "main_script.txt")

download_file(intro_script_file["id"], intro_script_path)
download_file(main_script_file["id"],  main_script_path)
print("✅ Scripts downloaded")

print("▶ Reading category...")
category_folder_id = get_folder_id("category")
category_files     = list_files(category_folder_id)
category_file      = next(f for f in category_files if f["name"] == "category.txt")
category           = download_text(category_file["id"]).lower()
print(f"✅ Category: {category}")

print("▶ Selecting music...")
music_folder_id    = get_folder_id("music")
category_folder_id = get_folder_id(category, parent_id=music_folder_id)
music_files        = [
    f for f in list_files(category_folder_id)
    if f["name"].lower().endswith((".mp3", ".wav", ".m4a", ".aac"))
]
selected_music_file = random.choice(music_files)
music_path = os.path.join(WORK_DIR, "music.mp3")
download_file(selected_music_file["id"], music_path)
print(f"✅ Music: {selected_music_file['name']}")

print("▶ Downloading metadata...")
metadata_folder_id = get_folder_id("metadata")
metadata_files     = list_files(metadata_folder_id)

title_file       = next(f for f in metadata_files if f["name"] == "title.txt")
description_file = next(f for f in metadata_files if f["name"] == "description.txt")
tags_file        = next(f for f in metadata_files if f["name"] == "tags.txt")

yt_title       = download_text(title_file["id"])
yt_description = download_text(description_file["id"])
yt_tags_raw    = download_text(tags_file["id"])
yt_tags        = [t.strip() for t in yt_tags_raw.split(",") if t.strip()]

if "shorts" not in [t.lower() for t in yt_tags]:
    yt_tags.append("Shorts")
if "#shorts" not in yt_description.lower():
    yt_description += "\n\n#Shorts"

print(f"✅ Title: {yt_title}")

# ── 7. FORCE 9:16 ────────────────────────────────────────────
OUT_W, OUT_H = 1080, 1920

def force_916(input_path, output_path, label=""):
    w, h = get_resolution(input_path)
    print(f"   Input: {w}x{h}")
    vf = (
        f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={OUT_W}:{OUT_H},setsar=1"
    )
    run([
        "ffmpeg", "-y", "-i", input_path,
        "-vf", vf,
        "-c:v", "libx264", "-crf", "15", "-preset", "slow",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "320k",
        "-movflags", "+faststart",
        output_path
    ], label)

intro_916 = os.path.join(WORK_DIR, "intro_916.mp4")
main_916  = os.path.join(WORK_DIR, "main_916.mp4")

force_916(intro_video, intro_916, "Converting intro → 9:16")
force_916(main_video,  main_916,  "Converting main  → 9:16")

# ── 8. WHISPER ───────────────────────────────────────────────
import whisper
print("▶ Loading Whisper medium model...")
model = whisper.load_model("medium")

def extract_audio(video_path, out_path):
    run(["ffmpeg", "-y", "-i", video_path, "-vn", "-q:a", "0", out_path],
        f"Extracting audio: {os.path.basename(video_path)}")

def get_words(audio_path):
    print(f"▶ Transcribing: {os.path.basename(audio_path)}")
    res = model.transcribe(audio_path, word_timestamps=True, language="en")
    words = []
    for seg in res["segments"]:
        for w in seg.get("words", []):
            word = w["word"].strip()
            if word:
                words.append({"word": word, "start": w["start"], "end": w["end"]})
    return words

intro_audio_path = os.path.join(WORK_DIR, "intro_audio.mp3")
main_audio_path  = os.path.join(WORK_DIR, "main_audio.mp3")

extract_audio(intro_916, intro_audio_path)
extract_audio(main_916,  main_audio_path)

intro_words = get_words(intro_audio_path)
main_words  = get_words(main_audio_path)
print(f"✅ Intro: {len(intro_words)} words | Main: {len(main_words)} words")

# ── 9. GROUP WORDS ───────────────────────────────────────────
def group_words(words, n=4):
    chunks = []
    for i in range(0, len(words), n):
        g = words[i:i+n]
        chunks.append((g[0]["start"], g[-1]["end"], " ".join(w["word"] for w in g)))
    return chunks

intro_chunks = group_words(intro_words)
main_chunks  = group_words(main_words)

# ── 10. ASS SUBTITLES ────────────────────────────────────────
def secs_to_ass(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def make_ass(chunks, out_path):
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "WrapStyle: 0\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,"
        "OutlineColour,BackColour,Bold,Italic,Underline,Strikeout,"
        "ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding\n"
        "Style: Default,Arial,72,&H00FFFFFF,&H0000FFFF,&H00000000,"
        "&HAA000000,-1,0,0,0,100,100,2,0,1,4,2,2,60,60,120,1\n\n"
        "[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )
    lines = [header]
    for (start, end, text) in chunks:
        dur_cs = max(1, int((end - start) * 100))
        ws     = text.split()
        n      = len(ws)
        per_cs = max(1, dur_cs // n) if n else dur_cs
        kt = ""
        for wi, w in enumerate(ws):
            k = per_cs if wi < n-1 else (dur_cs - per_cs*(n-1))
            kt += f"{{\\k{k}}}{w} "
        lines.append(
            f"Dialogue: 0,{secs_to_ass(start)},{secs_to_ass(end)},"
            f"Default,,0,0,0,,{{\\an5\\pos(540,1400)}}{kt.strip()}\n"
        )
    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

intro_ass = os.path.join(WORK_DIR, "intro.ass")
main_ass  = os.path.join(WORK_DIR, "main.ass")
make_ass(intro_chunks, intro_ass)
make_ass(main_chunks,  main_ass)
print("✅ ASS subtitles created")

# ── 11. BURN SUBTITLES ───────────────────────────────────────
intro_subbed = os.path.join(WORK_DIR, "intro_subbed.mp4")
main_subbed  = os.path.join(WORK_DIR, "main_subbed.mp4")

run([
    "ffmpeg", "-y", "-i", intro_916,
    "-vf", f"ass={intro_ass}",
    "-c:v", "libx264", "-crf", "15", "-preset", "slow",
    "-c:a", "aac", "-b:a", "320k", "-pix_fmt", "yuv420p",
    intro_subbed
], "Burning intro subtitles")

run([
    "ffmpeg", "-y", "-i", main_916,
    "-vf", f"ass={main_ass}",
    "-c:v", "libx264", "-crf", "15", "-preset", "slow",
    "-c:a", "aac", "-b:a", "320k", "-pix_fmt", "yuv420p",
    main_subbed
], "Burning main subtitles")

# ── 12. CONCAT ───────────────────────────────────────────────
concat_file = os.path.join(WORK_DIR, "concat.txt")
with open(concat_file, "w") as f:
    f.write(f"file '{intro_subbed}'\n")
    f.write(f"file '{main_subbed}'\n")

silent_final = os.path.join(WORK_DIR, "silent_final.mp4")
run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", concat_file,
    "-c:v", "libx264", "-crf", "15", "-preset", "slow",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
    silent_final
], "Concatenating videos")

# ── 13. MIX MUSIC ────────────────────────────────────────────
total_duration = get_duration(silent_final)
output_path    = os.path.join(WORK_DIR, "output_final.mp4")

run([
    "ffmpeg", "-y",
    "-i", silent_final,
    "-ss", "5", "-i", music_path,
    "-filter_complex",
    (
        f"[0:a]volume=1.0[voice];"
        f"[1:a]volume=0.10,"
        f"atrim=0:{total_duration},"
        f"asetpts=PTS-STARTPTS[music];"
        f"[voice][music]amix=inputs=2:duration=first:dropout_transition=3[aout]"
    ),
    "-map", "0:v",
    "-map", "[aout]",
    "-c:v", "copy",
    "-c:a", "aac", "-b:a", "320k",
    "-movflags", "+faststart",
    output_path
], "Mixing music + voice")

print(f"✅ Final video ready: {output_path}")

# ── 14. YOUTUBE UPLOAD ───────────────────────────────────────
print("▶ Uploading to YouTube...")

upload_success = False
yt_video_id    = None

try:
    yt_request = youtube_service.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title":       yt_title,
                "description": yt_description,
                "tags":        yt_tags,
                "categoryId":  "22"
            },
            "status": {
                "privacyStatus":           "public",
                "selfDeclaredMadeForKids": False
            }
        },
        media_body=MediaFileUpload(output_path, mimetype="video/mp4", resumable=True)
    )

    response = None
    while response is None:
        status_obj, response = yt_request.next_chunk()
        if status_obj:
            print(f"   Upload {int(status_obj.progress() * 100)}%")

    yt_video_id    = response["id"]
    upload_success = True
    print(f"✅ YouTube upload done! Video ID: {yt_video_id}")

except ResumableUploadError as e:
    if "uploadLimitExceeded" in str(e):
        # ── YouTube daily quota exceed ──────────────────────
        print("⚠️ YouTube daily upload quota exceed ho gayi!")
        print("   💾 Final video Drive pe save kar raha hun (retry ke liye)...")

        try:
            vfid = get_folder_id("video")

            # Pehle purane saare PENDING files delete karo (duplicates nahi chahiye)
            old_pending = drive_service.files().list(
                q=f"name='PENDING_YOUTUBE_UPLOAD.mp4' and '{vfid}' in parents and trashed=false",
                fields="files(id)"
            ).execute().get("files", [])

            for pf in old_pending:
                drive_service.files().delete(fileId=pf["id"]).execute()
                print("   🗑️ Old PENDING file deleted")

            # Ab naya PENDING upload karo
            media = MediaFileUpload(output_path, mimetype="video/mp4", resumable=True)
            drive_service.files().create(
                body={"name": "PENDING_YOUTUBE_UPLOAD.mp4", "parents": [vfid]},
                media_body=media,
                fields="id"
            ).execute()
            print("   ✅ PENDING_YOUTUBE_UPLOAD.mp4 → Drive/video/ mein save hua")

        except Exception as drive_err:
            print(f"   ❌ Drive pe save nahi ho saka: {drive_err}")

        notify_webhook(
            "quota_exceeded",
            f"YouTube quota exceeded. Title: {yt_title}. Final video Drive/video/PENDING_YOUTUBE_UPLOAD.mp4 mein hai."
        )
        print("🔴 Raw assets delete NAHI hue — kal retry possible hai.")
        sys.exit(0)   # GitHub Action ko fail mat karo

    else:
        # Koi aur upload error
        raise RuntimeError(f"❌ YouTube upload error: {e}")

except Exception as e:
    raise RuntimeError(f"❌ Upload error: {e}")

# ── 15. CLEANUP DRIVE (SIRF upload success ke baad) ──────────
if upload_success:
    notify_webhook("success", f"✅ Video live! YouTube ID: {yt_video_id} | Title: {yt_title}")
    print("\n▶ Cleaning Drive...")

    for folder_name in ["input", "images", "audio", "script", "category", "video", "metadata"]:
        try:
            fid = get_folder_id(folder_name)
            delete_folder_contents(fid)
            print(f"✅ Cleared: {folder_name}/")
        except Exception as e:
            print(f"⚠️ Could not clear {folder_name}: {e}")

    # ── 16. CHECK FOLDER → "delete" file daalo ──────────────
    try:
        check_folder_id = get_folder_id("check")

        # Koi bhi file ho — saari delete karo, phir "delete" naam ki file banao
        existing_files = list_files(check_folder_id)
        for f in existing_files:
            drive_service.files().delete(fileId=f["id"]).execute()
            print(f"   🗑️ check/ se hataya: {f['name']}")

        # "delete" file banao
        drive_service.files().create(
            body={"name": "delete", "parents": [check_folder_id]},
            fields="id"
        ).execute()
        print("✅ 'delete' file → check/ folder mein daal di")

    except Exception as e:
        print(f"⚠️ check folder mein file nahi dal saka: {e}")

    # ── 17. CLEANUP LOCAL ────────────────────────────────────
    shutil.rmtree(WORK_DIR)
    print("\n🧹 All cleaned up!")
    print("🎬 BizBolt pipeline complete!")
