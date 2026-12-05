import copy
import unittest
from blackboard.models import Snapshot, Course
from blackboard.incremental import crawl
from test_incremental import Session, item, CID, NOW


class ContentHealth(unittest.TestCase):
    def test_targeted_retry_preserves_other_courses_and_only_requests_selected(self):
        courses = [Course(CID, 'Math'), Course('_20_1', 'English')]
        session = Session([item(1)])
        first = Snapshot(user_id='user', courses=courses)
        crawl(session, first, courses, now=NOW)
        saved_other = copy.deepcopy(first.content_cache['courses']['_20_1'])
        session.calls.clear()
        session.retry_course_ids = {CID}
        session.items[0]['modified'] = '2026-10-05T00:00:00Z'
        result = copy.deepcopy(first)
        crawl(session, result, courses, previous=first, now=NOW)
        self.assertTrue(session.calls)
        self.assertTrue(any('/courses/_10_1/' in path for path in session.calls))
        self.assertTrue(all('_20_1' not in path for path in session.calls))
        self.assertEqual(result.content_cache['courses']['_20_1'], saved_other)
        self.assertEqual([n.to_dict() for n in result.content_nodes if n.course_id == '_20_1'],
                         [n.to_dict() for n in first.content_nodes if n.course_id == '_20_1'])
        self.assertEqual(result.content_cache['stats']['changed'], 1)

    def test_failed_course_has_reason_and_remains_incomplete(self):
        session = Session([item(1)]); session.fail = True
        snapshot = Snapshot(user_id='user', courses=[Course(CID, 'Math')])
        crawl(session, snapshot, snapshot.courses, now=NOW)
        info = snapshot.content_cache['courses'][CID]
        self.assertFalse(info['complete'])
        self.assertIn('temporarily', info['reasons'][0])
        self.assertEqual(snapshot.content_cache['stats']['incomplete_courses'], 1)
