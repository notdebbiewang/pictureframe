import os, sys, time, subprocess
import firebase_admin
from firebase_admin import credentials, storage

# add-ons for the .heic
import tempfile
from PIL import Image, ImageOps
import pillow_heif
pillow_heif.register_heif_opener()

IS_MAC    = sys.platform == "darwin"
KEY_PATH  = ("/Users/debbiewang/Documents/frame/grandmaprivatekey.json"
             if IS_MAC else "/home/orangepi/grandmaprivatekey.json")
BUCKET    = "grandma-screen.firebasestorage.app"
PHOTO_DIR = os.path.expanduser("~/frame_photos")
POLL_SECS = 60
EXTS      = (".jpg", ".jpeg", ".png", ".heic")
ROTATE = 90    # 90 = counterclockwise, 270 = clockwise, 0 = off

cred = credentials.Certificate(KEY_PATH)
firebase_admin.initialize_app(cred, {"storageBucket": BUCKET})
bucket = storage.bucket()
os.makedirs(PHOTO_DIR, exist_ok=True)

feh = None

def disable_blanking():
    if IS_MAC:
        return
    subprocess.run(["xset", "s", "off", "-dpms", "s", "noblank"],
    #s off disables the screensaver, s no blank stops the blank-screen variant, -dpms kills power-management sleep
                   env=dict(os.environ, DISPLAY=":0"))

def restart_feh():
    global feh
    if IS_MAC:
        print("[mac] would restart feh here")
        return
    if feh:
        feh.terminate()
    feh = subprocess.Popen(
        ["feh", "--fullscreen", "--hide-pointer",
         "--slideshow-delay", "30", PHOTO_DIR],
        env=dict(os.environ, DISPLAY=":0"))

def target_name(name):
    return os.path.splitext(name)[0] + ".jpg"

def sync_once():
    have = set(os.listdir(PHOTO_DIR))
    new = 0
    for blob in bucket.list_blobs():
        name = os.path.basename(blob.name)
        if not name.lower().endswith(EXTS):
            continue
        target = target_name(name)
        if target in have:
            continue
        tmp = os.path.join(tempfile.gettempdir(), name)
        blob.download_to_filename(tmp)
        img = ImageOps.exif_transpose(Image.open(tmp))
        if ROTATE:
            img = img.rotate(ROTATE, expand=True)
        img.convert("RGB").save(os.path.join(PHOTO_DIR, target),
                                "JPEG", quality=90)
        os.remove(tmp)
        print("downloaded:", target)
        new += 1
    return new

disable_blanking()

first = True
while True:
    try:
        changed = sync_once()
        dead = (feh is None or feh.poll() is not None) #crash recovery
        if (changed or first or dead) and os.listdir(PHOTO_DIR):
            restart_feh()
        first = False
    except Exception as e:
        print("error:", e)
    time.sleep(POLL_SECS)