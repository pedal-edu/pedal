"""Regression tests for exporting instructor feedback."""
import datetime
import json
import unittest

from pedal.core.commands import clear_report, gently
from pedal.core.location import Location
from pedal.resolvers import simple, statistics


class TestFeedbackExport(unittest.TestCase):
    def setUp(self):
        clear_report()

    def test_safe_fields_used_for_considered_and_final_feedback(self):
        feedback = gently("Try again", fields={'name': 'x', 'type': int, 'extra': object()},
                          safe_field_names=['name', 'type', 'missing'],
                          safe_field_converters={'type': lambda cls: cls.__name__})
        result = json.loads(statistics.resolve(clean=True))
        expected = {'name': 'x', 'type': 'int'}
        self.assertEqual(result['considered'][0]['fields'], expected)
        self.assertEqual(result['final']['data'], expected)
        self.assertIs(feedback.fields['type'], int)
        self.assertIn('extra', feedback.fields)

    def test_empty_allowlist(self):
        feedback = gently("Try again", fields={'location': 'ignored'}, safe_field_names=[])
        self.assertEqual(feedback.to_json()['fields'], {})
        self.assertIsNone(simple.resolve().to_json()['location'])

    def test_converters_without_an_allowlist(self):
        feedback = gently("Example", fields={'name': 'x', 'type': int},
                          safe_field_converters={'type': lambda cls: cls.__name__})
        self.assertEqual(feedback.to_json()['fields'], {'name': 'x', 'type': 'int'})

    def test_recursive_fields_and_shared_values(self):
        shared = [Location(3), datetime.date(2025, 9, 1)]
        items = [shared, shared]
        items.append(items)
        feedback = gently("Try again", fields={'items': items})
        feedback.fields['parent'] = feedback
        exported = json.loads(json.dumps(feedback.to_json()))['fields']
        self.assertEqual(exported['items'][0], [Location(3).to_json(), '2025-09-01'])
        self.assertEqual(exported['items'][0], exported['items'][1])
        self.assertEqual(exported['items'][2], '<recursive>')
        self.assertEqual(exported['parent'], '<recursive>')
        self.assertIs(items[2], items)
        result = json.loads(statistics.resolve(clean=True))
        self.assertEqual(result['considered'][0]['fields'], exported)
        self.assertEqual(result['final']['data'], exported)

    def test_feedback_referring_back_to_final_result(self):
        feedback = gently("Try again")
        final = simple.resolve()
        feedback.fields['result'] = final
        exported = json.loads(json.dumps(final.to_json()))
        self.assertEqual(exported['data']['result'], '<recursive>')
        nested = json.loads(json.dumps(feedback.to_json()))
        self.assertEqual(nested['fields']['result']['data'], '<recursive>')

    def test_nested_feedback_and_unusual_keys(self):
        child = gently("Nested", fields={'private': 1}, safe_field_names=[])
        parent = gently("Outer", fields={('x', 1): child, 'values': {42}, 'span': datetime.timedelta(days=-1)})
        fields = json.loads(json.dumps(parent.to_json()))['fields']
        self.assertEqual(fields["('x', 1)"]['fields'], {})
        self.assertEqual(fields['values'], [42])
        self.assertEqual(fields['span'], '-1 day, 0:00:00')
