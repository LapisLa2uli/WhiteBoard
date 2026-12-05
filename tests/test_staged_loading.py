import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from blackboard.models import Snapshot, Course, ContentNode
import present


class StagedLoadingTests(unittest.TestCase):
    def test_cached_files_available_before_reconciliation_and_account_bound(self):
        from blackboard.incremental import restore_visible_content
        from test_incremental import Session, item, run, CID
        session = Session([item(1)])
        saved = run(session)
        fresh = Snapshot(user_id=saved.user_id, courses=saved.courses)
        restore_visible_content(session, fresh, Snapshot.from_dict(saved.to_dict()))
        self.assertEqual(len(fresh.content_nodes), len(saved.content_nodes))
        self.assertFalse(fresh.files_indexed)
        for change in ('user', 'origin', 'scope'):
            fresh = Snapshot(user_id=saved.user_id, courses=saved.courses)
            if change == 'user': fresh.user_id = 'another-user'
            if change == 'origin': session.base_url = 'https://other.example'
            if change == 'scope': fresh.sync_scope = 'unselected-course'
            restore_visible_content(session, fresh, saved)
            self.assertEqual(fresh.content_nodes, [])
            session.base_url = 'https://school.example'

    def test_links_published_before_sizes_and_partial_index_is_loadable(self):
        from test_incremental import Session, item, run
        from unittest.mock import Mock
        session = Session([item(1), item(2)])
        stages = []
        def metadata(paths):
            self.assertIn('file_links', stages)
            return dict.fromkeys(paths, 123)
        session.get_file_metadata_many = metadata
        def stage(snapshot, name):
            stages.append(name)
            self.assertEqual(len(snapshot.content_nodes), 2)
            self.assertFalse(snapshot.files_indexed)
            if name == 'file_links':
                self.assertFalse(any(n.size_known for n in snapshot.content_nodes))
            present.publish_stage(snapshot)
            try:
                result = present.build_state(include_content=True)
                self.assertTrue(result['content_loaded'])
                self.assertEqual(len(result['content_nodes']), 2)
                self.assertIn('sizes', result['content_notice'])
            finally:
                present.publish_stage(None)
        result = run(session, on_stage=stage)
        self.assertEqual(stages, ['file_links', 'file_sizes', 'content_checkpoint'])
        self.assertTrue(all(n.size_bytes == 123 for n in result.content_nodes))

    def test_checkpoint_survives_restart_without_replacing_complete_cache(self):
        import data
        import blackboard.store as storage
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'snapshot.json'
            with patch.object(data, 'SNAPSHOT_PATH', path), patch.object(storage, 'SNAPSHOT_PATH', path), patch.object(storage, 'DATA_DIR', Path(folder)):
                store = storage.Store()
                store.snapshot = Snapshot(courses=[Course(id='a', name='Checkpoint')])
                store.save_dashboard()
                self.assertEqual(present.load_snapshot().courses[0].name, 'Checkpoint')
                self.assertIn('indexing', present.load_snapshot().errors)
                self.assertFalse(path.exists())
                store.snapshot.files_indexed = True
                store.save_cache()
                self.assertFalse(path.with_name('dashboard.json').exists())
                store.snapshot.courses[0].name = 'Incomplete refresh'
                store.save_dashboard()
                self.assertEqual(present.load_snapshot().courses[0].name, 'Checkpoint')

    def test_contents_are_not_complete_before_indexing(self):
        import server
        result = {'content_nodes': [], 'content_loaded': False, 'files_indexed': False, 'revision': 1}
        with patch.object(server, 'build_state', return_value=result), patch.dict(server.progress, busy=True):
            response = server.handle('/api/content')
            self.assertFalse(response['content_loaded'])
            self.assertTrue(response['content_indexing'])

    def test_live_stage_is_a_copy_and_cancellation_restores_disk_view(self):
        snapshot=Snapshot(courses=[Course(id='a',name='One')])
        present.publish_stage(snapshot)
        snapshot.courses.clear()
        self.assertEqual(len(present.load_snapshot().courses),1)
        present.publish_stage(None)
        self.assertIsNone(present._live_snapshot)

    def test_google_status_does_not_build_dashboard(self):
        import server
        with patch.object(server,'build_state',side_effect=AssertionError('expensive state')), patch.object(server,'load_account',return_value={}):
            self.assertIn('google',server.handle('/api/google/status'))
