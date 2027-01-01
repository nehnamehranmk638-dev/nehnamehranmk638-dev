"""Check GitHub API date alignment and handling of incomplete calendar data."""
from datetime import date, timedelta
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import activity


class CalendarTest(unittest.TestCase):
    def test_day_boundary(self):
        friday = date(2027, 1, 1)
        saturday = friday + timedelta(days=1)
        sunday = saturday + timedelta(days=1)
        with patch.object(activity, "fetch_calendar") as fetch:
            fetch.return_value.days = {saturday: 3, sunday: 4}
            values = [1] * 370
            self.assertEqual(activity.align_profile_day(values, friday, friday), (values, friday))
            fetch.assert_not_called()
            values, day = activity.align_profile_day(values, friday, saturday)
            self.assertEqual((len(values), values[-1], day), (371, 3, saturday))
            values, day = activity.align_profile_day(values, saturday, sunday)
            self.assertEqual((len(values), values[-2:], day), (365, [3, 4], sunday))

    def test_recent_counts(self):
        end = date(2027, 1, 1)
        days = [{"date": str(end - timedelta(days=i)), "contributionCount": i}
                for i in range(30)]
        calendar = {"weeks": [{"contributionDays": days}]}
        result = {"data": {"user": {"contributionsCollection": {"contributionCalendar": calendar}}}}
        with patch.object(activity, "urlopen", return_value=BytesIO(json.dumps(result).encode())):
            self.assertEqual(activity.recent_counts(end, "test"), list(reversed(range(30))))
        days.pop()
        with patch.object(activity, "urlopen", return_value=BytesIO(json.dumps(result).encode())):
            with self.assertRaises(KeyError):
                activity.recent_counts(end, "test")


if __name__ == "__main__":
    unittest.main()
