"""Read-only document metadata aggregation; all external interfaces are stubbed."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class DocumentMetadata(unittest.TestCase):
    def setUp(self):
        self.collection = Mock()
        with patch.dict(sys.modules, {
            'chromadb':SimpleNamespace(PersistentClient=Mock(return_value=SimpleNamespace(
                get_or_create_collection=Mock(return_value=self.collection)))),
            'ollama':SimpleNamespace(embed=Mock()),
            'llama_index.llms.ollama':SimpleNamespace(Ollama=Mock()),
        }):
            path=Path(__file__).resolve().parents[1]/'app/rag.py'
            spec=importlib.util.spec_from_file_location('document_metadata_rag',path)
            self.rag=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.rag)

    def test_aggregates_existing_metadata_without_exposing_paths_or_guessing_pages(self):
        self.collection.get.return_value={'metadatas':[
            {'file_name':'z.pdf','course':'Networking','file_size':2048,
             'file_type':'application/pdf','last_modified_date':'2026-10-07',
             'page_label':'7','file_path':'PRIVATE_PATH','custom':'PRIVATE_VALUE'},
            {'file_name':'a.txt','course':'OS'},
            {'file_name':'z.pdf','course':'Networking','page_label':'7'},
        ]}
        self.assertEqual(self.rag.get_documents(),[
            {'file':'a.txt','course':'OS','passage_count':1},
            {'file':'z.pdf','course':'Networking','passage_count':2,'file_size':2048,
             'file_type':'application/pdf','last_modified_date':'2026-10-07'},
        ])
        self.collection.get.assert_called_once_with(include=['metadatas'])
        self.collection.delete.assert_not_called()
        self.collection.query.assert_not_called()

    def test_sparse_metadata_and_zero_bytes_are_not_invented_or_dropped(self):
        self.collection.get.return_value={'metadatas':[
            {'file_name':'notes.txt','file_size':0,'file_type':None,'last_modified_date':''},
            {'course':'OS'},
        ]}
        self.assertEqual(self.rag.get_documents(),[
            {'file':'notes.txt','course':None,'file_size':0,'passage_count':1}])

    def test_empty_collection(self):
        self.collection.get.return_value={'metadatas':[]}
        self.assertEqual(self.rag.get_documents(),[])


if __name__ == '__main__':
    unittest.main()
