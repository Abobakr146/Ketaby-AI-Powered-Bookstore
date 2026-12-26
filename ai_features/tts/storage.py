# """
# storage.py
# Decides where each chunk's audio lives on the server and saves it safely.
# """
# import hashlib
# import os
# import re
# import tempfile
# from pathlib import Path


# class AudioStorage:
#     def __init__(self, root: Path):
#         self.root = Path(root)

#     def path_for(self, book_id, chunk_no: int, text: str, voice: str, speed: float) -> Path:
#         # the hash changes if the text or speed changes, so stale audio is not reused
#         # "pauses-v3": bump it when the way audio is built changes
#         digest = hashlib.sha256(f"pauses-v3|{speed}|{text}".encode()).hexdigest()[:12]
#         safe_book = re.sub(r"[^A-Za-z0-9_-]", "_", str(book_id))
#         return self.root / safe_book / f"{chunk_no}_{voice}_{digest}.wav"

#     def save(self, path: Path, write) -> None:
#         # write to a temp file, then rename: no half-written audio is ever served
#         path.parent.mkdir(parents=True, exist_ok=True)
#         fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
#         os.close(fd)
#         try:
#             write(tmp)
#             os.replace(tmp, path)
#         finally:
#             if os.path.exists(tmp):
#                 os.remove(tmp)







"""
storage.py
Decides where each chunk's audio lives on the server and saves it safely.
"""
import hashlib
import os
import re
import tempfile
from pathlib import Path


class AudioStorage:
    def __init__(self, root: Path):
        self.root = Path(root)

    def path_for(self, book_id, chunk_no: int, text: str, voice: str, speed: float) -> Path:
        # the hash changes if the text or speed changes, so stale audio is not reused
        # "pauses-v5": bump it when the way audio is built changes
        digest = hashlib.sha256(f"pauses-v5|{speed}|{text}".encode()).hexdigest()[:12]
        safe_book = re.sub(r"[^A-Za-z0-9_-]", "_", str(book_id))
        return self.root / safe_book / f"{chunk_no}_{voice}_{digest}.wav"

    def save(self, path: Path, write) -> None:
        # write to a temp file, then rename: no half-written audio is ever served
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        os.close(fd)
        try:
            write(tmp)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
