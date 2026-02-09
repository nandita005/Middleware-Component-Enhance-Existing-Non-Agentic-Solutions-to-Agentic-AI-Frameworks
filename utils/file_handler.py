import os

UPLOAD_DIR = "uploads"

def save_files_locally(files):
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    saved = []
    for f in files:
        path = os.path.join(UPLOAD_DIR, f.filename)
        f.save(path)
        saved.append(path)
    return saved
