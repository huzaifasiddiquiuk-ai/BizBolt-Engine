# ============================================================
#  BizBolt — main_video.py v2 FINAL
#  Drive se main images + audio download
#  Cinematic Ken Burns video → Drive pe upload
# ============================================================

import os, io, json, glob, subprocess, shutil, random, time
from googleapiclient.errors import HttpError
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload

# ── 1. AUTH ──────────────────────────────────────────────────
def get_drive_service():
    creds_data = json.loads(os.environ["DRIVE_CREDENTIALS"])
    token_data  = json.loads(os.environ["YOUTUBE_TOKEN"])

    creds = Credentials(
        token         = token_data.get("token"),
        refresh_token = token_data.get("refresh_token"),
        token_uri     = creds_data["installed"]["token_uri"],
        client_id     = creds_data["installed"]["client_id"],
        client_secret = creds_data["installed"]["client_secret"],
        scopes=[
            "https://www.googleapis.com/auth/drive",
            "https://www.googleapis.com/auth/youtube.upload"
        ]
    )
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("drive", "v3", credentials=creds)

service = get_drive_service()
print("✅ Drive authenticated")

# ── 2. DRIVE HELPERS ─────────────────────────────────────────
MAIN_FOLDER_ID = "1GpGEuFxkYXYQnMFuD1qz-zBKj9NmJQbE"

def get_folder_id(name, parent_id=MAIN_FOLDER_ID):
    fresh = get_drive_service()
    results = fresh.files().list(
        q=(
            f"name='{name}' and '{parent_id}' in parents and "
            f"mimeType='application/vnd.google-apps.folder' and trashed=false"
        ),
        fields="files(id, name)"
    ).execute()
    files = results.get("files", [])
    if not files:
        raise FileNotFoundError(f"❌ Folder not found: {name}")
    return files[0]["id"]

def list_files(folder_id):
    fresh = get_drive_service()
    results = fresh.files().list(
        q=f"'{folder_id}' in parents and trashed=false",
        fields="files(id, name)", orderBy="name"
    ).execute()
    return results.get("files", [])

def download_file(file_id, local_path):
    fresh = get_drive_service()
    request = fresh.files().get_media(fileId=file_id)
    with open(local_path, "wb") as f:
        downloader = MediaIoBaseDownload(f, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()

def upload_file(local_path, name, parent_id, mime="video/mp4"):
    for attempt in range(3):
        try:
            fresh = get_drive_service()

            # Purani file delete karo
            existing = fresh.files().list(
                q=f"name='{name}' and '{parent_id}' in parents and trashed=false",
                fields="files(id)"
            ).execute().get("files", [])

            for f in existing:
                try:
                    fresh.files().delete(fileId=f["id"]).execute()
                    print(f"   🗑️ Deleted old: {name}")
                except:
                    pass

            if existing:
                time.sleep(4)

            # Upload
            media    = MediaFileUpload(local_path, mimetype=mime, resumable=True)
            meta     = {"name": name, "parents": [parent_id]}
            uploaded = fresh.files().create(
                body=meta, media_body=media, fields="id"
            ).execute()
            print(f"   ✅ Uploaded: {name}")
            return uploaded["id"]

        except Exception as e:
            print(f"   ⚠️ Attempt {attempt+1} failed: {e}")
            if attempt < 2:
                print(f"   🔄 Retrying in 5 sec...")
                time.sleep(5)
            else:
                raise RuntimeError(f"❌ Upload failed after 3 attempts: {e}")

# ── 3. SETUP ─────────────────────────────────────────────────
WORK_DIR   = "/tmp/main_work"
IMAGES_DIR = os.path.join(WORK_DIR, "images")
CLIPS_DIR  = os.path.join(WORK_DIR, "clips")
os.makedirs(IMAGES_DIR, exist_ok=True)
os.makedirs(CLIPS_DIR,  exist_ok=True)

# ── 4. HELPERS ───────────────────────────────────────────────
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

# ── 5. DOWNLOAD IMAGES ───────────────────────────────────────
print("▶ Downloading main images...")
images_folder_id = get_folder_id("images")
all_image_files  = list_files(images_folder_id)
image_files      = [f for f in all_image_files if f["name"].lower().endswith(".jpg")]

if not image_files:
    raise FileNotFoundError(
        f"❌ images/ folder mein koi .jpg nahi mila!\n"
        f"   Available: {[f['name'] for f in all_image_files]}"
    )

local_images = []
for f in image_files:
    local_path = os.path.join(IMAGES_DIR, f["name"])
    download_file(f["id"], local_path)
    local_images.append(local_path)
    print(f"   ✅ {f['name']}")

local_images = sorted(local_images)
print(f"✅ {len(local_images)} images downloaded")

# ── 6. DOWNLOAD AUDIO ────────────────────────────────────────
print("▶ Downloading main audio...")
audio_folder_id = get_folder_id("audio")
audio_files     = list_files(audio_folder_id)

print(f"   Available: {[f['name'] for f in audio_files]}")

main_audio_file = next(
    (f for f in audio_files if "main" in f["name"].lower()),
    None
)

if main_audio_file is None:
    raise FileNotFoundError(
        f"❌ Main audio nahi mila!\n"
        f"   Available: {[f['name'] for f in audio_files]}"
    )

audio_path = os.path.join(WORK_DIR, "main.mp3")
download_file(main_audio_file["id"], audio_path)
print(f"✅ Main audio downloaded: {main_audio_file['name']}")

# ── 7. VIDEO GENERATION ──────────────────────────────────────
OUT_W, OUT_H = 1080, 1920
FPS          = 30

audio_duration   = get_duration(audio_path)
num_images       = len(local_images)
duration_per_img = audio_duration / num_images
frames_per_img   = max(int(duration_per_img * FPS), 1)
drift_frames     = round(audio_duration * FPS) - (frames_per_img * num_images)

print(f"✅ Audio: {audio_duration:.2f}s | Images: {num_images} | Per image: {duration_per_img:.2f}s")

zoom_styles = [
    ("'min(zoom+0.0008,1.15)'", "'(iw-ow/zoom)/2'",                       "'(ih-oh/zoom)/2'"),
    ("'min(zoom+0.0008,1.15)'", "'0'",                                     "'ih-oh/zoom'"),
    ("'min(zoom+0.0008,1.15)'", "'iw-ow/zoom'",                            "'0'"),
    ("'1.10'",                  f"'(iw-ow/zoom)/2*(on/{frames_per_img})'", "'(ih-oh/zoom)/2'"),
    ("'1.10'",                  f"'(iw-ow/zoom)/2*(1-on/{frames_per_img})'","'(ih-oh/zoom)/2'"),
    (f"'if(eq(on,1),1.15,max(zoom-0.0008,1.00))'", "'(iw-ow/zoom)/2'",    "'(ih-oh/zoom)/2'"),
]

clip_paths = []
for i, img_path in enumerate(local_images):
    clip_out = os.path.join(CLIPS_DIR, f"clip_{i:03d}.mp4")
    clip_paths.append(clip_out)

    d_frames = frames_per_img + (drift_frames if i == num_images - 1 else 0)
    d_secs   = d_frames / FPS
    z, x, y  = zoom_styles[i % len(zoom_styles)]

    vf = (
        f"scale=2160:2160:flags=lanczos,"
        f"zoompan=z={z}:x={x}:y={y}:d={d_frames}:s={OUT_W}x{OUT_H}:fps={FPS},"
        f"eq=brightness=0.03:contrast=1.10:saturation=1.40,"
        f"unsharp=5:5:0.6:5:5:0.0,"
        f"vignette=PI/6,"
        f"format=yuv420p"
    )

    run([
        "ffmpeg", "-y", "-loop", "1", "-i", img_path,
        "-vf", vf, "-t", str(d_secs),
        "-c:v", "libx264", "-crf", "15", "-preset", "slow", "-an",
        clip_out
    ], f"Clip {i+1}/{num_images}")

# ── 8. CROSSFADE TRANSITIONS ─────────────────────────────────
XFADE_DUR = 0.4
if num_images == 1:
    merged = clip_paths[0]
else:
    current = clip_paths[0]
    for i in range(1, num_images):
        merged_out = os.path.join(WORK_DIR, f"merged_{i:03d}.mp4")
        offset     = max(0, get_duration(current) - XFADE_DUR)
        run([
            "ffmpeg", "-y", "-i", current, "-i", clip_paths[i],
            "-filter_complex",
            f"[0][1]xfade=transition=fade:duration={XFADE_DUR}:offset={offset:.4f},format=yuv420p[v]",
            "-map", "[v]",
            "-c:v", "libx264", "-crf", "15", "-preset", "slow", "-an",
            merged_out
        ], f"Crossfade {i}/{num_images-1}")
        current = merged_out
    merged = current

# ── 9. MUX AUDIO ─────────────────────────────────────────────
output_path = os.path.join(WORK_DIR, "final.mp4")
run([
    "ffmpeg", "-y",
    "-i", merged, "-i", audio_path,
    "-map", "0:v", "-map", "1:a",
    "-c:v", "copy", "-c:a", "aac", "-b:a", "320k",
    "-movflags", "+faststart",
    output_path
], "Muxing audio")

print(f"✅ Main video ready: {output_path}")

# ── 10. UPLOAD TO DRIVE ──────────────────────────────────────
video_folder_id = get_folder_id("video")
upload_file(output_path, "final.mp4", video_folder_id)
print("✅ Main video uploaded to Drive")

# ── 11. CLEANUP LOCAL ────────────────────────────────────────
shutil.rmtree(WORK_DIR)
print("🧹 Main work cleaned!")
