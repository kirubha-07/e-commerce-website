# optimize_images.py
import os
import sys
from PIL import Image

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PROJECT_ROOT, 'to_uploads')
DEST_DIR = os.path.join(PROJECT_ROOT, 'static', 'uploads')

# settings
MAX_LONGEST = 1200           # max longest side for product detail
THUMBNAIL_LONGEST = 400      # optional thumbnail size (not generated separately here)
JPEG_QUALITY = 82
GENERATE_WEBP = True         # set False to skip .webp generation

os.makedirs(DEST_DIR, exist_ok=True)

def optimize_image(src_path, dest_base):
    try:
        im = Image.open(src_path).convert('RGB')
        w,h = im.size
        scale = min(1.0, MAX_LONGEST / max(w,h))
        if scale < 1.0:
            new_size = (int(w*scale), int(h*scale))
            im = im.resize(new_size, Image.LANCZOS)
        jpg_path = dest_base + '.jpg'
        im.save(jpg_path, 'JPEG', quality=JPEG_QUALITY, optimize=True)
        if GENERATE_WEBP:
            webp_path = dest_base + '.webp'
            im.save(webp_path, 'WEBP', quality=80, method=6)
        return True
    except Exception as e:
        print("Error:", src_path, e)
        return False

def main():
    if not os.path.isdir(SRC_DIR):
        print("Source folder not found:", SRC_DIR)
        print("Place your original JPEGs in this folder or pass folder path as first arg.")
        return
    for fname in os.listdir(SRC_DIR):
        name_lower = fname.lower()
        if not name_lower.endswith(('.jpg', '.jpeg', '.png', '.webp')):
            continue
        src = os.path.join(SRC_DIR, fname)
        base = os.path.splitext(fname)[0].replace(' ', '_').lower()
        dest_base = os.path.join(DEST_DIR, base)
        print("Processing:", fname, "->", os.path.basename(dest_base) + '.jpg')
        ok = optimize_image(src, dest_base)
        if not ok:
            print("Failed:", fname)
    print("Done. Check:", DEST_DIR)

if __name__ == '__main__':
    main()
