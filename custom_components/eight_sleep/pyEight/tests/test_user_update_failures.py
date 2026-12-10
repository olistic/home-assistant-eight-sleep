import unittest
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

from custom_components.eight_sleep.pyEight.eight import EightSleep
from custom_components.eight_sleep.pyEight.exceptions import RequestError


def _user(user_id, update_user):
    user = MagicMock()
    user.user_id = user_id
    user.update_user = update_user
    return user


class TestUserUpdateFailures(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.eight = EightSleep("test@example.com", "password", "America/New_York")
        self.eight.update_maintenance_insert = AsyncMock()

    async def test_one_user_failing_still_updates_the_other(self):
        healthy = AsyncMock()
        self.eight.users = {
            "left": _user("left", AsyncMock(side_effect=RequestError("504"))),
            "right": _user("right", healthy),
        }

        await self.eight.update_user_data()

        healthy.assert_awaited_once()

    async def test_every_user_failing_raises(self):
        # Swallowing this made the coordinator report success during cloud
        # outages, so entities kept showing the last values as if current.
        self.eight.users = {
            "left": _user("left", AsyncMock(side_effect=RequestError("timeout"))),
            "right": _user("right", AsyncMock(side_effect=RequestError("timeout"))),
        }

        with self.assertRaises(RequestError):
            await self.eight.update_user_data()

        self.eight.update_maintenance_insert.assert_not_awaited()

    async def test_the_away_user_answering_alone_still_raises(self):
        # The away user (an administrator elsewhere) has no data on this bed,
        # so its success must not keep the bed user's stale values available.
        bed_user = _user("left", AsyncMock(side_effect=RequestError("504")))
        self.eight.users = {
            "left": bed_user,
            "away": _user("away", AsyncMock()),
        }

        with patch.object(
            EightSleep, "bed_users", new_callable=PropertyMock, return_value=[bed_user]
        ):
            with self.assertRaises(RequestError):
                await self.eight.update_user_data()
