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
