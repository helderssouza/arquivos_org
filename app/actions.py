import os
import shutil
from .db import HistoryDB
from .providers import FileInfo

history = HistoryDB()

def keep(items):
    for i in items:
        history.log("keep", i.path, f"{i.source}:{i.relpath}")

def move(items, target_folder):
    os.makedirs(target_folder, exist_ok=True)
    for i in items:
        dst = os.path.join(target_folder, os.path.basename(i.path))
        shutil.move(i.path, dst)
        history.log("move", i.path, f"to {dst}")

def copy(items, target_folder):
    os.makedirs(target_folder, exist_ok=True)
    for i in items:
        dst = os.path.join(target_folder, os.path.basename(i.path))
        shutil.copy2(i.path, dst)
        history.log("copy", i.path, f"to {dst}")

from PySide6.QtWidgets import QMessageBox

def sync_copy(items, target_base_folder, overwrite=False, progress_cb=None):
    """
    Copia arquivos para o target_base_folder recriando a estrutura de pastas (relpath).
    Respeita a flag de overwrite e emite eventos de progresso.
    """
    total = len(items)
    if total == 0: return
    
    for idx, i in enumerate(items):
        try:
            dst = os.path.normpath(os.path.join(target_base_folder, i.relpath))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            
            if os.path.exists(dst):
                if not overwrite:
                    if progress_cb: progress_cb(int(((idx+1)/total) * 100))
                    continue
            
            shutil.copy2(i.path, dst)
            history.log("sync_copy", i.path, f"to {dst}")
        except Exception as e:
            print(f"Erro ao copiar {i.path}: {e}")
            
        if progress_cb: progress_cb(int(((idx+1)/total) * 100))

def sync_move(items, target_base_folder, overwrite=False, progress_cb=None):
    total = len(items)
    if total == 0: return
    
    for idx, i in enumerate(items):
        try:
            dst = os.path.normpath(os.path.join(target_base_folder, i.relpath))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            
            if os.path.exists(dst):
                if not overwrite:
                    if progress_cb: progress_cb(int(((idx+1)/total) * 100))
                    continue
                os.remove(dst) # remove original para o move não dar erro
            
            shutil.move(i.path, dst)
            history.log("sync_move", i.path, f"to {dst}")
        except Exception as e:
            print(f"Erro ao mover {i.path}: {e}")
            
        if progress_cb: progress_cb(int(((idx+1)/total) * 100))

def delete(items):
    for i in items:
        os.remove(i.path)
        history.log("delete", i.path, f"{i.source}:{i.relpath}")