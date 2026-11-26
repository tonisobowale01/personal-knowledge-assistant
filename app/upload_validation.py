"""Bounded PDF/text extraction and private, short-lived pre-index previews."""
import hashlib
import io
import json
import re
import secrets
import threading
import time
from pathlib import Path

from llama_index.core.schema import Document
from pypdf import PdfReader

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 500
MAX_CHARACTERS = 2_000_000
PREVIEW_CHARACTERS = 1500
PREVIEW_TTL = 15 * 60
MAX_PREVIEWS = 4
PREVIEW_DIR = Path(__file__).resolve().parents[1] / '.run' / 'upload-previews'
_lock = threading.Lock()


class UploadValidationError(ValueError):
    pass


def validate_filename(filename):
    if (not filename or len(filename) > 200 or filename in {'.', '..'}
            or any(c in filename for c in '/\\:<>"|?*')
            or any(ord(c) < 32 for c in filename)
            or filename.endswith((' ', '.'))):
        raise UploadValidationError('Use a simple filename without folders or special path characters.')
    if Path(filename).suffix.lower() not in {'.pdf', '.txt'}:
        raise UploadValidationError('Only PDF and .txt files are supported.')
    if filename.split('.')[0].upper() in {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}:
        raise UploadValidationError('This filename is reserved on Windows. Rename the file and try again.')


def extract_document(contents, filename):
    """Extract once using the same pypdf page-text method as the existing reader."""
    validate_filename(filename)
    if not contents:
        raise UploadValidationError('This file is empty. Choose a file containing notes.')
    if len(contents) > MAX_BYTES:
        raise UploadValidationError('This file exceeds the 20 MB upload limit. Split it into smaller files.')
    pages = []
    if filename.lower().endswith('.pdf'):
        if not contents.lstrip().startswith(b'%PDF-'):
            raise UploadValidationError('This file is not a valid PDF, even though its name ends in .pdf.')
        try:
            pdf = PdfReader(io.BytesIO(contents))
            if pdf.is_encrypted:
                raise UploadValidationError('Password-protected PDFs are not supported. Upload an unlocked copy.')
            if len(pdf.pages) > MAX_PAGES:
                raise UploadValidationError('This PDF exceeds the 500-page limit. Split it into smaller files.')
            labels = pdf.page_labels
            count = 0
            for index, page in enumerate(pdf.pages):
                text = page.extract_text() or ''
                count += len(text)
                if count > MAX_CHARACTERS:
                    raise UploadValidationError('This document has too much extracted text. Split it into smaller files.')
                pages.append((str(labels[index]), text))
        except UploadValidationError:
            raise
        except Exception as exc:
            raise UploadValidationError('Could not read this PDF. It may be damaged or use an unsupported format.') from exc
    else:
        try:
            encoding = 'utf-16' if contents.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
            text = contents.decode(encoding)
        except UnicodeError as exc:
            raise UploadValidationError('Save this text file as UTF-8 or UTF-16, then try again.') from exc
        if len(text) > MAX_CHARACTERS:
            raise UploadValidationError('This document has too much extracted text. Split it into smaller files.')
        if '\x00' in text or sum(ord(c) < 32 and c not in '\n\r\t' for c in text) > max(1, len(text) * .01):
            raise UploadValidationError('This does not appear to be a readable text file. Choose a PDF or plain-text file.')
        pages = [(None, text)]

    readable = [(label, text) for label, text in pages if any(c.isalnum() for c in text)]
    if not readable:
        raise UploadValidationError('No readable text was found. Scanned or image-only PDFs need OCR before uploading.')
    blank = len(pages) - len(readable)
    sparse = sum(sum(not c.isspace() for c in text) < 50 for _, text in readable)
    warnings = []
    if blank:
        warnings.append(f'{blank} of {len(pages)} pages have no readable extracted text. They may be blank, scanned, or image-only; Ash will not search their images.')
    if sparse:
        warnings.append(f'{sparse} text-bearing {"pages" if filename.lower().endswith(".pdf") else "sections"} contain fewer than 50 non-space characters. Short slides can be valid; check the preview.')
    if '\ufffd' in ''.join(text for _, text in readable):
        warnings.append('The extracted text contains replacement characters. Some words may not be readable.')
    if filename.lower().endswith('.pdf'):
        warnings.append('Text extraction does not verify reading order, tables, diagrams, or answer accuracy.')
    documents = [Document(text=text, metadata={
        'file_name': filename, **({'page_label': label} if label is not None else {})
    }) for label, text in readable]
    preview = '\n\n'.join((f'Page {label}\n' if label is not None else '') + text.strip() for label, text in readable)
    report = {
        'filename': filename, 'bytes': len(contents),
        'total_pages': len(pages) if filename.lower().endswith('.pdf') else None,
        'text_pages': len(readable) if filename.lower().endswith('.pdf') else None,
        'characters': sum(len(text) for _, text in pages),
        'warnings': warnings, 'preview': preview[:PREVIEW_CHARACTERS],
        'preview_truncated': len(preview) > PREVIEW_CHARACTERS,
    }
    return documents, report


def _paths(token):
    if not re.fullmatch(r'[a-f0-9]{32}', token or ''):
        raise UploadValidationError('This preview is invalid. Check the file again.')
    return PREVIEW_DIR / f'{token}.json', PREVIEW_DIR / f'{token}.bin'


def _remove(token):
    for path in _paths(token):
        path.unlink(missing_ok=True)


def _expire():
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for path in PREVIEW_DIR.glob('*.bin'):
        if re.fullmatch(r'[a-f0-9]{32}', path.stem) and not path.with_suffix('.json').exists() and time.time() - path.stat().st_mtime > PREVIEW_TTL:
            path.unlink(missing_ok=True)
    # Only our random-token files are eligible; no user notes or other logs.
    files = sorted((p for p in PREVIEW_DIR.glob('*.json') if re.fullmatch(r'[a-f0-9]{32}', p.stem)), key=lambda p: p.stat().st_mtime)
    for path in files:
        if time.time() - path.stat().st_mtime > PREVIEW_TTL:
            _remove(path.stem)
    files = [p for p in files if p.exists()]
    while len(files) >= MAX_PREVIEWS:
        _remove(files.pop(0).stem)


def create_preview(contents, filename):
    documents, report = extract_document(contents, filename)
    token = secrets.token_hex(16)
    with _lock:
        _expire()
        meta, binary = _paths(token)
        try:
            binary.write_bytes(contents)
            meta.write_text(json.dumps({
                'report': report, 'sha256': hashlib.sha256(contents).hexdigest(),
                'documents': [{'text': doc.text, 'metadata': doc.metadata} for doc in documents],
            }), encoding='utf-8')
        except Exception:
            _remove(token)
            raise
    return {**report, 'preview_token': token, 'expires_in_seconds': PREVIEW_TTL}


def consume_preview(token):
    with _lock:
        meta, binary = _paths(token)
        if not meta.exists() or not binary.exists() or time.time() - meta.stat().st_mtime > PREVIEW_TTL:
            raise UploadValidationError('This preview expired or was already used. Check the file again.')
        payload = json.loads(meta.read_text(encoding='utf-8'))
        contents = binary.read_bytes()
        _remove(token)
    if hashlib.sha256(contents).hexdigest() != payload['sha256']:
        raise UploadValidationError('The preview file changed. Check the file again.')
    documents = [Document(**doc) for doc in payload['documents']]
    return contents, documents, payload['report']
