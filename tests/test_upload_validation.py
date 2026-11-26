import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from pypdf import PdfWriter
from app import upload_validation as uploads


class UploadValidation(unittest.TestCase):
    def pdf(self, encrypted=False):
        writer = PdfWriter()
        writer.add_blank_page(width=200,height=200)
        if encrypted:
            writer.encrypt('secret')
        stream=io.BytesIO();writer.write(stream)
        return stream.getvalue()

    def test_text_validation_and_html_sample_is_plain_text(self):
        docs,report=uploads.extract_document(b'<script>Useful notes</script>', 'notes.txt')
        self.assertEqual(docs[0].text,'<script>Useful notes</script>')
        self.assertIsNone(report['total_pages'])
        self.assertEqual(report['preview'],'<script>Useful notes</script>')
        self.assertTrue(report['warnings'])
        self.assertEqual(uploads.extract_document('Notes'.encode('utf-16'),'notes.txt')[0][0].text,'Notes')

    def test_reject_empty_unsupported_binary_and_large(self):
        for contents,name in [(b'','notes.txt'),(b'  ','notes.txt'),(b'notes','notes.exe'),(b'%PDF-no','../notes.pdf'),(b'notes','CON.txt'),(b'a\x00b','notes.txt'),(b'\x80','notes.txt'),(b'not pdf','notes.pdf')]:
            with self.subTest(name=name,contents=contents):
                with self.assertRaises(uploads.UploadValidationError): uploads.extract_document(contents,name)
        with patch.object(uploads,'MAX_BYTES',2):
            with self.assertRaisesRegex(uploads.UploadValidationError,'20 MB'): uploads.extract_document(b'Notes','notes.txt')

    def test_reject_encrypted_corrupt_and_image_only_pdf(self):
        for data,message in [(self.pdf(True),'Password-protected'),(b'%PDF-broken','Could not read'),(self.pdf(),'No readable text')]:
            with self.assertRaisesRegex(uploads.UploadValidationError,message): uploads.extract_document(data,'notes.pdf')

    def test_pdf_page_quality_and_capped_sample(self):
        pages=[Mock(extract_text=Mock(return_value='Useful text '*200)),Mock(extract_text=Mock(return_value='')),Mock(extract_text=Mock(return_value='Short'))]
        pdf=Mock(is_encrypted=False,pages=pages,page_labels=['1','2','3'])
        with patch.object(uploads,'PdfReader',return_value=pdf):
            docs,report=uploads.extract_document(b'%PDF-fake','notes.pdf')
        self.assertEqual(len(docs),2)
        self.assertEqual(report['total_pages'],3)
        self.assertEqual(report['text_pages'],2)
        self.assertEqual(docs[1].metadata['page_label'],'3')
        self.assertEqual(len(report['preview']),1500)
        self.assertTrue(report['preview_truncated'])
        self.assertTrue(any('no readable' in warning for warning in report['warnings']))
        with patch.object(uploads,'PdfReader',return_value=pdf),patch.object(uploads,'MAX_PAGES',2):
            with self.assertRaisesRegex(uploads.UploadValidationError,'500-page'): uploads.extract_document(b'%PDF-fake','notes.pdf')
        with patch.object(uploads,'MAX_CHARACTERS',2):
            with self.assertRaisesRegex(uploads.UploadValidationError,'too much extracted'): uploads.extract_document(b'Notes','notes.txt')

    def test_preview_reuses_extraction_and_is_single_use(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(uploads,'PREVIEW_DIR',Path(folder)):
            result=uploads.create_preview(b'Useful study notes','notes.txt')
            self.assertEqual(len(list(Path(folder).iterdir())),2)
            with patch.object(uploads,'extract_document',side_effect=AssertionError('must not extract twice')):
                contents,docs,report=uploads.consume_preview(result['preview_token'])
            self.assertEqual(contents,b'Useful study notes')
            self.assertEqual(docs[0].text,'Useful study notes')
            self.assertEqual(report['filename'],'notes.txt')
            self.assertEqual(list(Path(folder).iterdir()),[])
            with self.assertRaises(uploads.UploadValidationError): uploads.consume_preview(result['preview_token'])
            with self.assertRaises(uploads.UploadValidationError): uploads.consume_preview('../outside')

    def test_preview_expiration_and_capacity(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(uploads,'PREVIEW_DIR',Path(folder)),patch.object(uploads,'MAX_PREVIEWS',2):
            first=uploads.create_preview(b'Useful notes','one.txt')
            uploads.create_preview(b'Useful notes','two.txt')
            latest=uploads.create_preview(b'Useful notes','three.txt')
            with self.assertRaises(uploads.UploadValidationError): uploads.consume_preview(first['preview_token'])
            with patch.object(uploads,'PREVIEW_TTL',-1):
                with self.assertRaisesRegex(uploads.UploadValidationError,'expired'): uploads.consume_preview(latest['preview_token'])


if __name__=='__main__':unittest.main()
