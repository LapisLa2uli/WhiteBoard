import queue
import unittest
from unittest.mock import patch
from host import workers
import server


class BridgeBoundsTests(unittest.TestCase):
    def test_full_queue_rejects_without_spawning_threads(self):
        pending=queue.Queue(maxsize=1);pending.put(lambda:None)
        with patch.object(workers,'_queue',pending),patch.object(workers,'_started',True):
            self.assertFalse(workers.submit(lambda:None))

    def test_invalid_selection_fails_before_dispatch(self):
        for value in ('not-a-list',[{}],['x'*513]):
            with self.assertRaises(ValueError):server.handle('/api/download',{'ids':value})
