"""Session-local, bounded sharing. Cancelling a subscription never cancels the source."""
from collections import OrderedDict
from concurrent.futures import Future
from lts_research.lts.network import Pool as ThreadPoolExecutor
from copy import deepcopy
from threading import RLock


class Reads:
    def __init__(self, capacity=128, workers=5):
        self.pool = ThreadPoolExecutor(max_workers=workers)
        self.lock = RLock()
        self.pending = {}
        self.cache = OrderedDict()
        self.capacity = capacity
        self.fetches = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.pool.shutdown(wait=True)

    def subscribe(self, key, fetch, *, cache, share):
        ticket = Future()
        with self.lock:
            if cache and key in self.cache:
                self.cache.move_to_end(key)
                ticket.set_result(deepcopy(self.cache[key]))
                return ticket
            job = self.pending.get(key) if share else None
            if job is None:
                self.fetches += 1
                job = self.pool.submit(fetch)
                if share:
                    self.pending[key] = job
                job.add_done_callback(lambda done: self._finish(key, done, cache))

        def deliver(done):
            if ticket.set_running_or_notify_cancel():
                try:
                    ticket.set_result(deepcopy(done.result()))
                except Exception as exc:
                    ticket.set_exception(exc)

        job.add_done_callback(deliver)
        return ticket

    def _finish(self, key, job, cache):
        with self.lock:
            if self.pending.get(key) is job:
                del self.pending[key]
            if cache and job.exception() is None:
                self.cache[key] = job.result()
                if len(self.cache) > self.capacity:
                    self.cache.popitem(last=False)
