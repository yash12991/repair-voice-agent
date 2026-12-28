import unittest
from unittest.mock import patch
from app.graph import build_graph

class GraphRouting(unittest.TestCase):
    def test_confirm_routes_to_detail(self):
        with patch('app.graph.ChatGoogleGenerativeAI') as model:
            model.side_effect = RuntimeError('offline')
            result = build_graph().invoke({'raw_input': '1', 'text': 'hello'})
        self.assertEqual(result['decision'], 'human_handoff')
        self.assertIn('Extraction failed', result['reason'])

    def test_cancel_skips_model(self):
        with patch('app.graph.ChatGoogleGenerativeAI', side_effect=AssertionError('unexpected model call')):
            result = build_graph().invoke({'raw_input': '2'})
        self.assertEqual(result['decision'], 'cancel')

    def test_safety_flags_take_priority_over_questions(self):
        from app.graph import after_detail
        for flag in ('urgent', 'cannot_attend', 'do_not_call'):
            self.assertEqual(after_detail({'details': {flag: True, 'customer_question': 'what is the price?'}}), 'decision')

    def test_empty_text_skips_model(self):
        with patch('app.graph.ChatGoogleGenerativeAI', side_effect=AssertionError('unexpected model call')):
            result = build_graph().invoke({'raw_input': '1', 'text': '   '})
        self.assertEqual(result['decision'], 'human_handoff')
        self.assertIn('missing or unclear', result['reason'])

if __name__ == '__main__':
    unittest.main()
