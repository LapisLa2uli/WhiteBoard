"""Bounded daemon workers for trusted UI bridge requests."""
import queue
import threading

_queue = queue.Queue(maxsize=32)
_lock = threading.Lock()
_started = False


def _worker():
    while True:
        task = _queue.get()
        try:
            task()
        except Exception:
            # Bridge tasks report errors to their callers; a failed callback
            # must not permanently consume one of the available workers.
            pass
        finally:
            _queue.task_done()


def submit(task):
    global _started
    with _lock:
        if not _started:
            for _ in range(6):
                threading.Thread(target=_worker, daemon=True, name='wb-bridge').start()
            _started = True
    try:
        _queue.put_nowait(task)
        return True
    except queue.Full:
        return False
