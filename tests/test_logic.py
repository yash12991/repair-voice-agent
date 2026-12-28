import unittest
from app.logic import classify_call, decide, format_slot, format_slots

class Policies(unittest.TestCase):
    def test_format_slots(self):
        self.assertEqual(format_slot('09:00'), '9:00 AM')
        self.assertEqual(format_slot('14:00'), '2:00 PM')
        self.assertEqual(format_slots(['11:00', '14:00']), '11:00 AM or 2:00 PM')
        self.assertEqual(format_slots(['09:00', '11:00', '16:00']), '9:00 AM, 11:00 AM or 4:00 PM')
    def test_invalid_and_no_answer(self):
        self.assertEqual(classify_call('7'), 'invalid_input')
        self.assertEqual(classify_call('NO_ANSWER'), 'no_answer')
        self.assertEqual(decide('no_answer')[0], 'human_handoff')
    def test_cancellation(self):
        self.assertEqual(decide('cancelled')[0], 'cancel')
    def test_contradiction_and_urgent(self):
        self.assertEqual(decide('confirmed', {'cannot_attend': True})[0], 'human_handoff')
        self.assertEqual(decide('confirmed', {'urgent': True})[0], 'human_handoff')
    def test_ambiguous_and_do_not_call(self):
        self.assertEqual(decide('confirmed', {'preferred_time_text':'after lunch'})[0], 'human_handoff')
        self.assertEqual(decide('confirmed', {'do_not_call': True})[0], 'human_handoff')
    def test_reschedule_only_needs_exact_slot(self):
        self.assertEqual(decide('reschedule', {'preferred_slot': '16:00'})[0], 'reschedule')
        self.assertEqual(decide('reschedule', {'preferred_time_text': 'later'})[0], 'human_handoff')

if __name__ == '__main__': unittest.main()
