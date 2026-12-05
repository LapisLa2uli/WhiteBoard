import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import blackboard.store as storage
from blackboard.models import Snapshot, Course, ContentNode


class ContentCheckpointTests(unittest.TestCase):
    def test_completed_courses_survive_restart_without_deleting_failed_scopes(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(storage, 'load_settings', return_value={'base_url':'https://school.example'}), patch.object(storage, 'SNAPSHOT_PATH', Path(folder)/'snapshot.json'):
            old = Snapshot(user_id='u', courses=[Course('a','A'),Course('b','B')],
                           content_nodes=[ContentNode(id='old',course_id='b')],
                           content_cache={'origin':'https://school.example','user_id':'u','courses':{'b':{'records':{'old':{'missing':0}}}}})
            new = copy.deepcopy(old)
            new.content_nodes = [ContentNode(id='new',course_id='a')]
            new.content_cache['courses'] = {'a':{'complete':True,'records':{'new':{}}},'b':{'complete':False,'records':{}}}
            store=storage.Store();store.snapshot=new
            store.save_content_checkpoint(old)
            restored=storage.Store();restored.snapshot=copy.deepcopy(old)
            self.assertTrue(restored.apply_content_checkpoint('https://school.example','u'))
            self.assertEqual({n.id for n in restored.snapshot.content_nodes},{'old','new'})
            self.assertEqual(restored.snapshot.content_cache['courses']['b'],old.content_cache['courses']['b'])
            self.assertFalse(restored.apply_content_checkpoint('https://other.example','u'))
            self.assertFalse(restored.apply_content_checkpoint('https://school.example','other'))
