"""Process-wide serialization for SQLite writes shared by intake workers."""

from threading import RLock


# Extraction and downloading remain concurrent; only write transactions that
# target the same catalog are serialized within this process.
SQLITE_WRITE_LOCK = RLock()

# PyMuPDF's Tesseract/Leptonica OCR path uses process-global state and is not
# safe to invoke concurrently from harvest workers.
OCR_LOCK = RLock()
