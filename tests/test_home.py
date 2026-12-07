import sys
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_home import build


class HomeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "writing").mkdir()
        shutil.copytree(ROOT / "writing/why-write", self.root / "writing/why-write")
        shutil.copytree(ROOT / "scripts/templates", self.root / "scripts/templates")
        shutil.copy2(ROOT / "home.css", self.root / "home.css")
        self.original = (self.root / "writing/why-write/index.html").read_text(encoding="utf-8")

    def publish_fixture(self, slug, day, title):
        folder = self.root / "writing" / slug
        folder.mkdir()
        content = (self.original.replace('2026-11-14', f'2026-11-{day:02d}')
                   .replace('November 14, 2026', f'November {day}, 2026')
                   .replace('0. Why Write?', title))
        (folder / "index.html").write_text(content, encoding="utf-8")

    def test_generate_homepage_and_preserve_original(self):
        result = build(self.root)
        self.assertIn('<h1 class="header-title">Making Sense of the Data</h1>', result)
        self.assertNotIn('class="home-intro"', result)
        self.assertNotIn('class="featured-analysis-copy"', result)
        self.assertNotIn('class="sidebar-about"', result)
        self.assertNotIn('>More analyses<', result)
        self.assertNotIn('<h2 id="research-title">Analyses</h2>', result)
        self.assertNotIn('<h2 id="sidebar-writing-title">Writing</h2>', result)
        self.assertEqual(result.count('class="analysis-tile'), 5)
        self.assertIn('class="top-analyses"', result)
        self.assertIn('class="analysis-tile analysis-tile--wide" href="./analyses/medi-cal-enrollment/"', result)
        titles = ('U.S. Healthcare Spending', 'Primary Care Across New England',
                  'Dialysis &amp; Public Transit', 'U.S. Healthcare at Scale',
                  'Medi-Cal’s Fee-for-Service Reversal')
        positions = [result.index(title) for title in titles]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('src="./analyses/medi-cal-enrollment/ffs-scenarios.svg"', result)
        self.assertIn('srcset="./analyses/medi-cal-enrollment/ffs-scenarios-mobile.svg"', result)
        self.assertIn('class="enrollment-summary"', result)
        self.assertNotIn('class="enrollment-stat"', result)
        self.assertLess(positions[-1], result.index('class="home-essays"'))
        self.assertIn('class="tile-chart map-layout primary-visual"', result)
        self.assertNotIn('class="small-analyses"', result)
        self.assertEqual(result.count('class="tile-heading"'), 5)
        self.assertEqual(result.count('class="tile-caption"'), 5)
        self.assertEqual(result.count('class="tile-chart'), 5)
        self.assertLess(result.index('class="home-essays"'), result.index('class="home-earlier"'))
        self.assertLess(result.index('U.S. Healthcare at Scale'), result.index('class="home-essays"'))
        self.assertIn('Dialysis &amp; Public Transit', result)
        self.assertIn('Major payers in 2024 · spending in billions of dollars', result)
        self.assertEqual(result.count('class="public-row"'), 5)
        for label in ('$1,645bn', '$1,118bn', '$932bn', '$557bn', '$118bn'):
            self.assertIn(label, result)
        self.assertIn('private health insurance 1,645, Medicare 1,118, Medicaid 932, out-of-pocket 557, and VA healthcare 118', result)
        self.assertNotIn('class="tile-footer"', result)
        self.assertNotIn('spending-four-panel.svg', result)
        self.assertRegex(result, r'href="\./home\.css\?v=[0-9a-f]{12}"')
        self.assertIn('href="./writing/why-write/"', result)
        self.assertEqual(result, build(self.root))
        self.assertEqual(self.original, (self.root / "writing/why-write/index.html").read_text(encoding="utf-8"))

    def test_latest_featured_four_previews_and_archive_link(self):
        for day in (15, 16, 17, 18, 19):
            self.publish_fixture(f"test-{day}", day, f"Test essay {day}")
        result = build(self.root)
        self.assertEqual(result.count('class="essay-preview'), 4)
        self.assertEqual(result.count('class="essay-preview essay-preview--latest"'), 1)
        self.assertIn("Test essay 19", result)
        self.assertNotIn("Test essay 15", result)
        self.assertLess(result.index("Test essay 19"), result.index("Test essay 18"))
        self.assertIn('href="./writing/"', result)

    def test_drafts_ignored_and_html_escaped(self):
        draft = self.root / "writing/draft"
        draft.mkdir()
        (draft / "index.html").write_text('<article data-status="draft"><h1>Ignore</h1></article>', encoding="utf-8")
        result = build(self.root)
        self.assertNotIn("Ignore", result)
        self.assertNotIn('<p class="essay-summary">', result)

    def test_css_version_changes_with_stylesheet(self):
        import re
        first = build(self.root)
        first_version = re.search(r'home\.css\?v=([0-9a-f]{12})', first).group(1)
        stylesheet = self.root / "home.css"
        stylesheet.write_bytes(stylesheet.read_bytes() + b"\n/* test cache invalidation */\n")
        updated = build(self.root)
        next_version = re.search(r'home\.css\?v=([0-9a-f]{12})', updated).group(1)
        self.assertNotEqual(first_version, next_version)
        self.assertIn('class="top-analyses"', updated)

    def test_invalid_publication_date_rejected(self):
        folder = self.root / "writing/broken"
        folder.mkdir()
        (folder / "index.html").write_text(self.original.replace('data-published="2026-11-14"', 'data-published="2026-11-20"'), encoding="utf-8")
        with self.assertRaises(ValueError):
            build(self.root)


if __name__ == "__main__":
    unittest.main()
