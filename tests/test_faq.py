import unittest
from app.faq import retrieve

class FAQRetrieval(unittest.TestCase):
    def test_inspection_fee_retrieved(self):
        self.assertTrue(any('299' in e['answer'] for e in retrieve('What is the inspection fee?')))
    def test_unknown_query(self):
        self.assertEqual(retrieve('volcano zebras'), [])
    def test_unknown_final_price(self):
        self.assertTrue(any('not known' in e['answer'] for e in retrieve('What is the final repair cost?')))
