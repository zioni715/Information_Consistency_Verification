from pathlib import Path
from sentence_transformers import SentenceTransformer
model = SentenceTransformer(str(Path(__file__).resolve().parents[1]/'models/mpnet'), device='cuda', local_files_only=True)
