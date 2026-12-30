"""The dashboard must keep answering while the history volume does not.

    cd backend && python -m unittest discover tests

A volume on NFS can stop for minutes at a time. SQLite waits for it, and when
that wait happened on the event loop nothing else ran: /login missed its
liveness probe and Kubernetes killed a process that had nothing wrong with it.
"""
import asyncio
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

_tmp = tempfile.TemporaryDirectory()
os.environ.update(
    MOCK="1", POLL_SECONDS="1", STATES_SECONDS="2",
    SETTINGS_PATH=os.path.join(_tmp.name, "settings.json"),
    HISTORY_PATH=os.path.join(_tmp.name, "history.db"),
)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from app import history, main  # noqa: E402

STALL = 1.5      # how long the volume does not answer
PROMPT = 0.5     # what still counts as answering


class StalledVolume(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.stalled = threading.Event()
        self.web = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app), base_url="http://test")

    async def asyncTearDown(self):
        await self.web.aclose()
        # a stall left over from this test would be timed as part of the next
        main.tracker.history._thread.submit(lambda: None).result()

    def stall(self, method):
        """Make one method of the store hang the way a dead mount does."""
        real = getattr(history.History, method)

        def slow(store, *args, **kwargs):
            self.stalled.set()
            time.sleep(STALL)
            return real(store, *args, **kwargs)

        return mock.patch.object(history.History, method, slow)

    async def assert_answers_during(self, work):
        task = asyncio.create_task(work)
        started = time.monotonic()
        while not self.stalled.is_set() and time.monotonic() - started < 5:
            await asyncio.sleep(0.01)
        self.assertTrue(self.stalled.is_set(), "the store was never reached")
        response = await self.web.get("/login")
        took = time.monotonic() - started
        self.assertEqual(response.status_code, 200)
        self.assertLess(took, PROMPT, "/login waited for the history volume")
        return await task

    async def test_login_answers_while_a_poll_is_being_written(self):
        with self.stall("commit"):
            await self.assert_answers_during(main.tracker._poll_once())

    async def test_login_answers_while_history_is_read(self):
        for method, path in (("read", "/api/history?range=1h"),
                             ("devices", "/api/history/devices"),
                             ("span", "/api/history/span")):
            with self.subTest(path=path), self.stall(method):
                self.stalled.clear()
                response = await self.assert_answers_during(self.web.get(path))
                self.assertEqual(response.status_code, 200)

    async def test_a_reader_is_refused_rather_than_kept_waiting(self):
        with self.stall("read"), mock.patch.object(history.Worker, "READ_TIMEOUT", 0.2):
            response = await self.web.get("/api/history?range=1h")
        self.assertEqual(response.status_code, 503)


class Backlog(unittest.TestCase):
    """What piles up during a stall is bounded, and what fits is kept."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = history.History(os.path.join(folder.name, "h.db"))
        self.worker = history.Worker(self.store)
        self.gate = threading.Event()
        self.addCleanup(self.gate.set)
        self.worker._thread.submit(self.gate.wait)   # the volume stops here

    def release(self):
        self.gate.set()
        self.worker._thread.shutdown(wait=True)
        self.addCleanup(self.store.close)

    def test_samples_taken_during_a_stall_land_in_their_own_minutes(self):
        start = 1_800_000_000 // 3600 * 3600
        for minute in range(4):
            self.worker.record([("agg", "net|down", float(minute))], start + minute * 60)
        self.release()
        points = self.store.read("agg", ["net|down"], start, start + 180)["net|down"]
        self.assertEqual([p[:2] for p in points],
                         [[start + m * 60, float(m)] for m in range(4)])

    def test_the_backlog_has_a_ceiling_and_recovers(self):
        self.worker.MAX_PENDING = 3
        with self.assertLogs("history", "WARNING") as logs:
            for _ in range(10):
                self.worker.record([("agg", "net|down", 1.0)], 1_800_000_000)
        self.assertEqual(self.worker._pending, 3)
        self.assertEqual(len(logs.records), 1)
        self.release()
        self.assertEqual(self.worker._pending, 0)


if __name__ == "__main__":
    unittest.main()
