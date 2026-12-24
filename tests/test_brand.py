"""Identità Nottra, nessun dato personale e nessun segreto nelle pagine pubbliche."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PUBLIC_GLOBS = [
    "README.md", "README.it.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md",
    "AI_AGENT_PROMPT.md", "dashboard.html", "site/*.html", "site/*.json",
    "docs/*.md",
]
PERSONAL = ("ahsen", "kurtoski", "feltre", "belluno", "ahsen-studio", "cshop0784", "ahsenkurtoski")
OFFICIAL_EMAILS = ("contact@nottra.is-a.dev", "hello@nottra.is-a.dev", "privacy@nottra.is-a.dev")


def public_files():
    files = []
    for pattern in PUBLIC_GLOBS:
        files.extend(ROOT.glob(pattern))
    return sorted({p for p in files if p.is_file()})


class BrandTests(unittest.TestCase):
    def test_no_personal_name_or_city_in_public_files(self):
        offenders = []
        for path in public_files():
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for word in PERSONAL:
                if word in text:
                    offenders.append(f"{path.relative_to(ROOT)}: {word}")
        self.assertEqual(offenders, [], "dati personali ancora pubblici: " + ", ".join(offenders))

    def test_nottra_brand_is_present_everywhere(self):
        for name in ("README.md", "README.it.md", "site/index.html", "site/autore.html",
                     "site/config.json", "site/manifest.json"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("Nottra", text, name)
        config = (ROOT / "site" / "config.json").read_text(encoding="utf-8")
        self.assertIn('"owner_name": "Nottra"', config)
        self.assertIn("nottra.is-a.dev", config)
        self.assertIn("github.com/nottra-dev", config)

    def test_contact_is_official_and_not_personal(self):
        for name in ("README.md", "README.it.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("gina-nottra.vercel.app", text, name)
            for email in OFFICIAL_EMAILS:
                self.assertIn(email, text, name)
            self.assertNotRegex(text.lower(), r"[a-z0-9._%+-]+@(gmail|hotmail|outlook|yahoo)\.", name)
        self.assertIn("contact@nottra.is-a.dev", (ROOT / "SECURITY.md").read_text(encoding="utf-8"))
        self.assertIn("privacy@nottra.is-a.dev", (ROOT / "SECURITY.md").read_text(encoding="utf-8"))
        self.assertIn("contact@nottra.is-a.dev", (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8"))
        self.assertIn("privacy@nottra.is-a.dev", (ROOT / "site" / "privacy.html").read_text(encoding="utf-8"))
        for name in ("site/index.html", "site/autore.html", "site/termini.html"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("contact@nottra.is-a.dev", text, name)
            self.assertNotRegex(text.lower(), r"[a-z0-9._%+-]+@(gmail|hotmail|outlook|yahoo)\.", name)

    def test_ecosystem_phrase_and_no_analytics(self):
        for name in ("README.md", "README.it.md", "site/index.html", "site/autore.html",
                     "site/privacy.html", "site/termini.html"):
            text = (ROOT / name).read_text(encoding="utf-8").lower()
            self.assertTrue("ecosistema nottra" in text or "nottra ecosystem" in text, name)
        for page in (ROOT / "site").glob("*.html"):
            text = page.read_text(encoding="utf-8")
            for needle in ("analytics.js", "analytics.config.js", "app.js", "gtag(", "googletagmanager"):
                self.assertNotIn(needle, text, f"{page.name}: {needle}")
        config = (ROOT / "site" / "config.json").read_text(encoding="utf-8")
        self.assertNotIn("ga4", config.lower())
        self.assertNotIn("cloudflare_token", config.lower())

    def test_mit_license_is_present(self):
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", license_text)
        self.assertIn("Permission is hereby granted", license_text)
        self.assertNotIn("Ahsen", license_text)

    def test_no_obvious_secrets_in_public_files(self):
        patterns = [
            re.compile(r"AIza[0-9A-Za-z_-]{35}"),
            re.compile(r"sk-[A-Za-z0-9]{20,}"),
            re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
            re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
        ]
        offenders = []
        for path in public_files():
            text = path.read_text(encoding="utf-8", errors="ignore")
            for pattern in patterns:
                if pattern.search(text):
                    offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [], "possibili segreti: " + ", ".join(offenders))


if __name__ == "__main__":
    unittest.main()
