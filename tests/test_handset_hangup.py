"""A carrier failure must leave End call usable only from the original page."""

import asyncio

import pytest

from app import phone
from app.limits import CallLimiter
from tests.phone_fakes import GOOD, SID, FakeTwilio


class FlakyCarrier(FakeTwilio):
    def __init__(self):
        super().__init__()
        self.attempts = 0

    def __call__(self, *args):
        if len(args) == 1:
            self.attempts += 1
            if self.attempts == 1:
                raise TimeoutError("syntheticPrivateMarker")
        return super().__call__(*args)


def test_end_call_retries_only_from_the_page_that_started_it(env):
    async def run():
        carrier = FlakyCarrier()
        desk = phone.CallDesk(CallLimiter(), phone.WatchHub(), client_factory=carrier)
        placed = await desk.place(GOOD, True, "en", "", "127.0.0.1", viewer="original")
        watch = placed["watch_id"]
        assert not await desk.hang_up(watch, "original")
        assert desk.limiter.active() == 1
        assert not await desk.hang_up(watch, "other")
        assert await desk.hang_up(watch, "original")
        assert not await desk.hang_up(watch, "original")
        assert carrier.attempts == 2 and carrier.ended == [f"{SID}:completed"]
        assert not desk._pending and desk.limiter.active() == 0

    asyncio.run(run())


@pytest.mark.parametrize("status", ["failed", "completed", "cancelled"])
def test_duplicate_click_and_simultaneous_disconnect_do_not_reopen_a_call(monkeypatch, env, status):
    async def run():
        carrier = FakeTwilio()
        desk = phone.CallDesk(CallLimiter(), phone.WatchHub(), client_factory=carrier)
        placed = await desk.place(GOOD, True, "en", "", "127.0.0.1", viewer="owner")
        watch = placed["watch_id"]
        token, = desk._pending
        updating = asyncio.Event()
        release = asyncio.Event()
        requests = []

        async def suspended(update):
            requests.append(update)
            updating.set()
            await release.wait()
            if status == "failed":
                raise TimeoutError("synthetic failure")
            update()

        monkeypatch.setattr(phone.asyncio, "to_thread", suspended)
        first = asyncio.create_task(desk.hang_up(watch, "owner"))
        await asyncio.wait_for(updating.wait(), 1)
        assert not await desk.hang_up(watch, "owner")
        desk._expire(token)
        if status == "cancelled":
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
        else:
            release.set()
            assert await first is (status == "completed")
        assert len(requests) == 1
        assert not await desk.hang_up(watch, "owner")
        assert not desk._sids and desk.limiter.active() == 0

    asyncio.run(run())
