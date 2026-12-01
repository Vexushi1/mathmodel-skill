"""Keep current review sections present once, under their declared owners."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from module06_sources import (
    CANONICAL_PATHS, CONTENT, FINAL, ROOT, SECTION_SOURCES, review_text, split_sections,
)


class Module06PreservationTests(unittest.TestCase):
    def copied_sources(self, destination: Path) -> None:
        for relative in CANONICAL_PATHS:
            path = destination / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, path)

    def assert_current_ownership(self, root: Path) -> None:
        self.assertEqual(len(SECTION_SOURCES), 11)
        live = review_text(root)
        for path in (CONTENT, FINAL):
            _, sections = split_sections((root / path).read_text(encoding="utf-8"))
            self.assertEqual(
                [heading for heading, _ in sections],
                [heading for heading, owner in SECTION_SOURCES if owner == path],
                path,
            )
        for heading, owner in SECTION_SOURCES:
            _, owned = split_sections((root / owner).read_text(encoding="utf-8"))
            matches = [body for key, body in owned if key == heading]
            self.assertEqual(len(matches), 1, (owner, heading))
            self.assertEqual(live.count(matches[0]), 1, (owner, heading))

    def test_business_sections_have_one_current_owner(self):
        self.assert_current_ownership(ROOT)

    def test_missing_leaf_or_section_cannot_pass_current_ownership(self):
        for relative in (CONTENT, FINAL):
            with self.subTest(missing_file=relative), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.copied_sources(root)
                (root / relative).unlink()
                with self.assertRaises(FileNotFoundError):
                    self.assert_current_ownership(root)
        for heading, relative in SECTION_SOURCES:
            with self.subTest(missing_section=heading), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.copied_sources(root)
                path = root / relative
                text = path.read_text(encoding="utf-8")
                _, sections = split_sections(text)
                section = next(body for key, body in sections if key == heading)
                path.write_text(text.replace(section, "", 1), encoding="utf-8")
                with self.assertRaises(AssertionError):
                    self.assert_current_ownership(root)

    def test_duplicate_canonical_heading_is_not_silently_selected(self):
        for heading, relative in SECTION_SOURCES:
            with self.subTest(heading=heading), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.copied_sources(root)
                path = root / relative
                text = path.read_text(encoding="utf-8")
                path.write_text(text + "\n" + heading + "\nDuplicate.\n", encoding="utf-8")
                with self.assertRaises(AssertionError):
                    self.assert_current_ownership(root)


if __name__ == "__main__":
    unittest.main()
