import os
import hashlib
from typing import List, Dict, Any

class FileInfo:
    def __init__(self, source, path, relpath, size, hash_value):
        self.source = source
        self.path = path
        self.relpath = relpath
        self.size = size
        self.hash_value = hash_value

    def to_dict(self):
        return {
            "source": self.source,
            "path": self.path,
            "relpath": self.relpath,
            "size": self.size,
            "hash_value": self.hash_value,
        }

class LocalDriveProvider:
    def __init__(self, source_name: str, folders: List[str]):
        self.source_name = source_name
        self.folders = [f for f in folders if os.path.exists(f)]

    def scan(self, progress_callback=None) -> List[FileInfo]:
        result = []
        # Total files estimate
        total_files = 0
        for root in self.folders:
            for dirpath, _, filenames in os.walk(root):
                total_files += len(filenames)

        processed = 0
        for root in self.folders:
            for dirpath, _, filenames in os.walk(root):
                for fn in filenames:
                    fullpath = os.path.join(dirpath, fn)
                    try:
                        info = os.stat(fullpath)
                        # We only hash if file is not 0 bytes to save time, or we hash everything.
                        # Since hashing takes time, we do it.
                        hash_val = self._hash_file(fullpath)
                        rel = os.path.relpath(fullpath, root)
                        fi = FileInfo(self.source_name, fullpath, rel, info.st_size, hash_val)
                        result.append(fi)
                    except Exception:
                        pass
                    finally:
                        processed += 1
                        if progress_callback and total_files > 0:
                            progress_callback(int((processed / total_files) * 100))
                            
        return result

    @staticmethod
    def _hash_file(path):
        digest = hashlib.md5()
        try:
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1024*1024), b""): # 1MB chunks instead of 8KB for faster hashing
                    digest.update(chunk)
            return digest.hexdigest()
        except Exception:
            return ""

def detect_cloud_folders():
    user_profile = os.environ.get("USERPROFILE", "")
    drives = {
        "local": [os.path.join(user_profile, "Documents"), os.path.join(user_profile, "Desktop"), os.path.join(user_profile, "Downloads")],
        "gdrive": [],
        "onedrive": []
    }
    
    if user_profile:
        # Detect OneDrive
        od_path = os.path.join(user_profile, "OneDrive")
        od_personal = os.path.join(user_profile, "OneDrive - Personal")
        if os.path.exists(od_path): drives["onedrive"].append(od_path)
        if os.path.exists(od_personal): drives["onedrive"].append(od_personal)
        
        # Detect Google Drive in User Profile
        for name in ["Google Drive", "My Drive", "Meu Drive"]:
            p = os.path.join(user_profile, name)
            if os.path.exists(p) and p not in drives["gdrive"]: drives["gdrive"].append(p)

    # Check common virtual drive letters for Google Drive
    for letter in "CDEFGHIJK":
        for name in ["My Drive", "Meu Drive", "Google Drive"]:
            p = f"{letter}:\\{name}"
            if os.path.exists(p) and p not in drives["gdrive"]:
                drives["gdrive"].append(p)
            
    return drives