import copy
import unittest
from unittest.mock import patch

from blackboard.assignment_details import Instructions, assignment_details
from blackboard.models import Assignment, Course, Snapshot

BASE = 'https://school.example'


class AssignmentDetailsTests(unittest.TestCase):
    def fixture(self):
        work = Assignment('work', 'course', 'Essay', content_id='content')
        record = {'raw': {'title': 'Essay', 'body': {'rawText': '<p>Read &amp; discuss.</p><p>Write an essay.</p><a href="/bbcswebdav/rubric.pdf">Rubric</a><iframe src="/bbcswebdav/reading.pdf"></iframe>'}},
                  'nodes': [{'kind': 'file', 'filename': 'Questions.docx', 'open_url': BASE + '/questions.docx'}]}
        snap = Snapshot(user_id='student', courses=[Course('course', 'English')], assignments=[work],
                        content_cache={'origin': BASE, 'user_id': 'student', 'courses': {'course': {'records': {'content': record}}}})
        return snap, work, record

    def test_description_embedded_files_and_attachments_survive_restart(self):
        snap, work, _ = self.fixture()
        snap = Snapshot.from_dict(snap.to_dict())
        result = assignment_details(snap, snap.assignments[0], BASE)
        self.assertTrue(result['details_available'])
        self.assertIn('Read & discuss.\n\nWrite an essay.', result['description'])
        self.assertEqual({l['url'] for l in result['attachments']}, {BASE+'/bbcswebdav/rubric.pdf', BASE+'/bbcswebdav/reading.pdf', BASE+'/questions.docx'})

    def test_untrusted_markup_is_text_and_unsafe_links_are_excluded(self):
        text, links = Instructions(BASE).read('<script>secret()</script><style>css</style><p>Hello</p><a href="javascript:evil()">Bad</a><a href="data:text/html,evil">Data</a><a href="https://user:password@example.com/">Userinfo</a><a href="https://resource.example/path?q=1&amp;x=2">Good</a>')
        self.assertNotIn('secret', text)
        self.assertNotIn('css', text)
        self.assertEqual(links, [{'url': 'https://resource.example/path?q=1&x=2', 'name': 'Good'}])

    def test_course_account_and_ambiguous_title_isolation(self):
        snap, work, record = self.fixture()
        work.content_id = ''
        self.assertTrue(assignment_details(snap, work, BASE)['details_available'])
        snap.content_cache['courses']['course']['records']['duplicate'] = copy.deepcopy(record)
        self.assertFalse(assignment_details(snap, work, BASE)['details_available'])
        work.content_id = 'content'
        work.course_id = 'other-course'
        self.assertFalse(assignment_details(snap, work, BASE)['details_available'])
        work.course_id = 'course'
        snap.content_cache['user_id'] = 'other-user'
        self.assertFalse(assignment_details(snap, work, BASE)['details_available'])
        snap.content_cache['user_id'] = 'student'
        self.assertFalse(assignment_details(snap, work, 'https://other.example')['details_available'])

    def test_empty_body_replaces_older_calendar_description(self):
        snap, work, record = self.fixture()
        work.description = 'Old instructions'
        record['raw']['body'] = ''
        self.assertEqual(assignment_details(snap, work, BASE)['description'], '')

    def test_instruction_link_keeps_exact_destination_when_opening(self):
        import server
        snap, work, record = self.fixture()
        url = 'https://resource.example/file.pdf?download=1&token=value#page=3'
        record['raw']['body'] = f'<a href="{url}">Reading</a>'
        with patch.object(server, 'load_settings', return_value={'base_url': BASE}), patch('present.load_snapshot', return_value=snap):
            self.assertEqual(server._launch_target({'url': url}), (url, 'Reading'))
