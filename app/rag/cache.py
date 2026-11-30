from pathlib import Path
import pickle
import faiss
from app.models.document import Document
#storage directory where we will save cached chunks and embeddings
STORAGE_DIR = Path("storage")

#get document folder using document id
def get_document_folder(document_id):
    """Returns the path storage/document_id WITHOUT creating it.
    Safe to call when only reading: a lookup for a missing document
    no longer leaves an empty folder behind."""
    return STORAGE_DIR / document_id

def ensure_document_folder(document_id):
    """Creates storage/document_id (and storage/ itself if missing) and returns it.
    Only the save_* functions call this. exist_ok=True means an existing
    folder is not an error."""
    folder = get_document_folder(document_id)
    folder.mkdir(parents=True, exist_ok=True)
    return folder
def save_chunks(document_id,chunks):
    folder = ensure_document_folder(document_id)
    if folder:
        with open(folder/"chunks.pkl",'wb') as file:
            pickle.dump(chunks,file)
def save_document(document_id,document:Document):
    folder = ensure_document_folder(document_id)
    if folder:
        with open(folder/"document.pkl",'wb') as file:
            pickle.dump(document,file)
def load_chunks(document_id):
    folder = get_document_folder(document_id)
    if folder:
        with open(folder/"chunks.pkl",'rb') as file:
            chunks = pickle.load(file)
    return chunks
def load_document(document_id):
    folder = get_document_folder(document_id)
    if folder:
        with open(folder/"document.pkl",'rb') as file:
            document = pickle.load(file)
    return document
def save_index(document_id,index):
    folder = ensure_document_folder(document_id)
    path = str(folder/"faiss.index")
    faiss.write_index(index,path)
def read_index(document_id):
    folder = get_document_folder(document_id)
    path = str(folder/"faiss.index")
    index = faiss.read_index(path)
    return index