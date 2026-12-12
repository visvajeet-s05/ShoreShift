"""Scheduler overlap guard test.

Two discovery runs must never execute concurrently: a manual trigger can arrive
while the scheduled tick is running, and stacking them multiplies provider load
and SQLite write contention.
"""
from __future__ import annotations

import threading

import pytest

from backend.workers import scheduler as scheduler_module


def test_concurrent_discovery_run_is_rejected(monkeypatch):
    scheduler = scheduler_module.NearRealTimeScheduler()
    started = threading.Event()
    release = threading.Event()

    def slow_run(force_all: bool = False):
        started.set()
        assert release.wait(timeout=10)
        return []

    monkeypatch.setattr(scheduler, "_run_due_discoveries_locked", slow_run)

    worker = threading.Thread(
        target=lambda: scheduler.run_due_discoveries(force_all=True), daemon=True
    )
    worker.start()
    assert started.wait(timeout=10), "first run did not start"

    with pytest.raises(scheduler_module.DiscoveryAlreadyRunning):
        scheduler.run_due_discoveries(force_all=True)

    release.set()
    worker.join(timeout=10)
    assert not worker.is_alive()

    # The lock must be released after the first run finishes.
    monkeypatch.setattr(scheduler, "_run_due_discoveries_locked", lambda force_all=False: [])
    assert scheduler.run_due_discoveries(force_all=True) == []
