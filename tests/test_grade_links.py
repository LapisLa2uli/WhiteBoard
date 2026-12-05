import unittest
from unittest.mock import patch

import present
import server
from blackboard.api import mygrades_path
from blackboard.models import Assignment, Course, Grade, Snapshot

BASE = 'https://school.example'
COURSE = '_10_1'
URL = BASE + '/webapps/assignment/uploadAssignment?course_id=_10_1&content_id=_20_1&mode=view'


class GradeLinkTests(unittest.TestCase):
    def rows(self, snapshot):
        with patch.object(present, 'load_settings', return_value={'base_url': BASE}), \
                patch.object(present, 'load_account', return_value={}):
            state = present._build_state(snapshot)
        return {row['id']: row for row in state['graded'] + state['pending']}

    def test_assignment_links_match_ids_content_ids_and_unique_titles_within_course(self):
        snapshot = Snapshot(courses=[Course(COURSE, 'Math'), Course('_11_1', 'English')], assignments=[
            Assignment('work', COURSE, 'Renamed', blackboard_url=URL, content_id='_20_1'),
            Assignment('title', COURSE, 'Title match', blackboard_url=URL + '#title'),
            Assignment('work', '_11_1', 'Other course', blackboard_url=BASE + '/other'),
        ], grades=[
            Grade('g1', COURSE, 'Original', score='8', assignment_id='work'),
            Grade('g2', COURSE, 'Content', score='8', assignment_id='_20_1'),
            Grade('g3', COURSE, ' TITLE  MATCH ', score='8'),
        ])
        rows = self.rows(snapshot)
        for identifier in ('g1', 'g2'):
            self.assertEqual(rows[identifier]['url'], URL)
            self.assertEqual(rows[identifier]['open_label'], 'Open in Blackboard')
        self.assertEqual(rows['g3']['url'], URL + '#title')
        with patch.object(server, 'load_settings', return_value={'base_url': BASE}), \
                patch('present.load_snapshot', return_value=snapshot):
            target, _ = server._launch_target({'url': rows['g1']['url'], 'title': 'Original'})
        self.assertEqual(target, URL)

    def test_pending_assignment_can_open_before_grade_is_posted(self):
        snapshot = Snapshot(courses=[Course(COURSE, 'Math')], assignments=[
            Assignment('pending', COURSE, 'Essay', status='submitted', blackboard_url=URL),
            Assignment('content', COURSE, 'Quiz', status='submitted', content_id='_21_1',
                       content_handler='resource/x-bb-assignment'),
        ])
        rows = self.rows(snapshot)
        self.assertEqual(rows['pending']['url'], URL)
        self.assertIn('content_id=_21_1', rows['content']['url'])
        self.assertIn('course_id=_10_1', rows['content']['url'])

    def test_missing_and_ambiguous_matches_open_course_grades_without_guessing(self):
        snapshot = Snapshot(courses=[Course(COURSE, 'Math')], assignments=[
            Assignment('a', COURSE, 'Duplicate', blackboard_url=URL),
            Assignment('b', COURSE, 'Duplicate', blackboard_url=URL + '#other'),
            Assignment('foreign', '_11_1', 'Unknown', blackboard_url=BASE + '/foreign'),
        ], grades=[Grade('g1', COURSE, 'Duplicate', score='8'),
                   Grade('g2', COURSE, 'Unknown', score='9')])
        for row in self.rows(snapshot).values():
            self.assertEqual(row['url'], BASE + mygrades_path(COURSE))
            self.assertEqual(row['open_label'], 'Open course grades')
            with patch.object(server, 'load_settings', return_value={'base_url': BASE}), \
                    patch('present.load_snapshot', return_value=snapshot):
                target, _ = server._launch_target({'url': row['url'], 'title': row['title']})
            self.assertEqual(target, row['url'])
