"""Offline checks for this profile. Run with python tests/test_profile.py."""

from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


class Images(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.items.append(dict(attrs))


class ProfileTest(unittest.TestCase):
    def test_calendar_version(self):
        card = (ROOT / "art/calendar.svg").read_bytes()
        version = sha256(card).hexdigest()[:16]
        url = "https://raw.githubusercontent.com/nehnamehranmk638-dev/nehnamehranmk638-dev/main/art/calendar.svg"
        self.assertEqual(README.count(f'src="{url}?v={version}"'), 1)
        self.assertEqual(ET.fromstring(card).tag, "{http://www.w3.org/2000/svg}svg")

    def test_local_art(self):
        images = Images()
        images.feed(README)
        self.assertTrue(images.items, "Expected images in README.md")
        for image in images.items:
            src = image.get("src", "")
            with self.subTest(src=src):
                self.assertTrue(src)
                self.assertIn("alt", image)  # Decorative icons may use empty alt.
                if src.startswith("https://"):
                    continue
                path = ROOT / urlsplit(src).path
                self.assertTrue(path.is_file(), f"Missing image: {src}")
                if path.suffix == ".svg":
                    svg = ET.parse(path).getroot()
                    self.assertEqual(svg.tag, "{http://www.w3.org/2000/svg}svg")
                    self.assertIn("viewBox", svg.attrib)

    def test_section_links(self):
        # GitHub drops the leading emoji but keeps the space as a hyphen.
        headings = re.findall(r"^## (.+)$", README, flags=re.MULTILINE)
        anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                   for h in headings}
        links = re.findall(r"\]\(#([^)]+)\)", README)
        self.assertTrue(links, "Expected a section navigation menu")
        for target in links:
            with self.subTest(target=target):
                self.assertIn(target, anchors)


if __name__ == "__main__":
    unittest.main()
