from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class SecurityAndMediaTests(SimpleTestCase):
    def test_postgresql_database_configured_without_sqlite_fallback(self):
        engine = settings.DATABASES["default"]["ENGINE"]
        self.assertIn("postgresql", engine)
        self.assertNotIn("sqlite", engine)

    def test_public_and_private_media_roots_are_strictly_separated(self):
        public_root = Path(settings.MEDIA_ROOT).resolve()
        private_root = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
        self.assertNotEqual(public_root, private_root)
        self.assertNotIn(public_root, private_root.parents)
        self.assertEqual(public_root.name, "public")
        self.assertEqual(private_root.name, "private")

    def test_security_headers_enabled(self):
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.X_FRAME_OPTIONS, "DENY")
        self.assertTrue(settings.SECURE_CONTENT_TYPE_NOSNIFF)
        self.assertEqual(settings.SECURE_REFERRER_POLICY, "same-origin")
