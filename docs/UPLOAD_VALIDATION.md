# Upload validation and extraction review

The UI uses two explicit steps:

1. **Check file** sends a PDF or text file to `/upload/preview`. No embeddings or index changes occur. The response includes page coverage, character count, warnings, and up to 1,500 characters of plain extracted text.
2. **Add to notes** sends the preview token and selected course to `/upload`. The backend reuses the cached extraction, then creates the existing structural chunks and embeddings. It does not extract the file again or call an answer model.

PDF extraction uses pypdf's page-by-page text extraction, the same underlying method as the previous LlamaIndex PDF reader. Existing chunking, retrieval, and answer models remain in place. Page labels are retained. Text files accept UTF-8 (with or without BOM) and UTF-16 with BOM; unknown encodings require saving a UTF-8 copy.

## Validation and limits

- Only `.pdf` and `.txt`; simple Windows-safe filenames.
- Empty files, unreadable text, invalid/corrupt PDFs, encrypted PDFs, and documents without readable text are rejected before changing a saved original or the index.
- Upload size: 20 MB. PDF length: 500 pages. Extracted text: 2 million characters. These bound ordinary local ingestion; they are not a security boundary for public untrusted uploads.
- Blank extraction pages and text-bearing pages with fewer than 50 non-space characters produce warnings. Short slides can be valid. Coverage is not a scan detector: a page with extracted text can still contain important images or broken reading order.
- Every PDF preview reminds the user that reading order, tables, diagrams, and answer accuracy are not validated. OCR is not included.

## Temporary data and confirmation

At most four preview pairs (original bytes and extracted text/report) are cached privately in `.run/upload-previews/`. Tokens expire after 15 minutes, and oldest previews may be evicted when creating another. Expired files are cleaned when a new preview is created; no background service or periodic task is started. A consumed token cannot be reused. Choosing another file hides the old UI preview; its cache expires normally.

The direct `/upload` file API remains available for existing clients and validates/extracts before indexing. The interactive UI always offers review before confirmation. Preview tokens are not authentication; Ash remains a local single-user application.

After a network failure during confirmation, check the document list before retrying. A confirmation can finish server-side even if the browser misses the response. The existing replacement operation remains nontransactional across the original file and ChromaDB: an embedding/storage failure after validation may still require retrying the original file. Keep originals.

## Checks

`tests/test_upload_validation.py` covers accepted text encodings, binary/empty/unsupported files, encryption/corruption, image-only PDFs, sparse/blank pages, preview bounds, cache expiry/eviction, and extraction reuse. Upload API tests verify worker execution, preview without saving/indexing, confirmation, token reuse rejection, and protection of saved originals from invalid inputs. Frontend tests cover review before indexing, safe plain-text rendering, confirmation payloads, duplicate prevention, size/type checks, and failure messages.
