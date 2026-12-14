import json
import os
from pathlib import Path
import subprocess
import sys

from django.test import SimpleTestCase


REPO_ROOT = Path(__file__).resolve().parents[2]


class SettingsSecurityTests(SimpleTestCase):
    def _run_settings_script(self, script, env_overrides):
        env = os.environ.copy()
        env["DJANGO_SETTINGS_MODULE"] = "backend.settings"
        env["DATABASE_URL"] = ""
        env["HOSTINGER_API_KEY"] = ""
        env["CLOUDFLARE_API_TOKEN"] = ""
        for key in (
            "ENVIRONMENT",
            "DEBUG",
            "SECRET_KEY",
            "ALLOWED_HOSTS",
            "CORS_ALLOWED_ORIGINS",
            "CORS_ALLOWED_ORIGIN_REGEXES",
            "CSRF_TRUSTED_ORIGINS",
        ):
            env.pop(key, None)
        env.update(env_overrides)
        return subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_production_without_secret_key_raises_improperly_configured(self):
        script = (
            "import django, os, dotenv; "
            "dotenv.load_dotenv = lambda *a, **kw: False; "
            "from django.core.exceptions import ImproperlyConfigured\n"
            "try:\n"
            "    django.setup()\n"
            "except ImproperlyConfigured as exc:\n"
            "    print(exc)\n"
            "    raise SystemExit(0)\n"
            "raise SystemExit(1)\n"
        )
        result = self._run_settings_script(
            script,
            {
                "ENVIRONMENT": "production",
                "SECRET_KEY": "",
                "DB_NAME": "pos",
                "DB_USER": "pos",
                "DB_PASSWORD": "pos",
                "DB_HOST": "localhost",
                "DB_PORT": "5432",
            },
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("SECRET_KEY", result.stdout)

    def test_production_cors_and_allowed_hosts_have_no_wildcard(self):
        script = (
            "import django, os, json, dotenv; "
            "dotenv.load_dotenv = lambda *a, **kw: False; "
            "django.setup(); "
            "from django.conf import settings; "
            "print(json.dumps({"
            "'cors_allow_all': settings.CORS_ALLOW_ALL_ORIGINS, "
            "'allowed_hosts': settings.ALLOWED_HOSTS"
            "}))"
        )
        result = self._run_settings_script(
            script,
            {
                "ENVIRONMENT": "production",
                "SECRET_KEY": "test-production-secret-key",
                "DB_NAME": "pos",
                "DB_USER": "pos",
                "DB_PASSWORD": "pos",
                "DB_HOST": "localhost",
                "DB_PORT": "5432",
            },
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        data = json.loads(result.stdout)
        self.assertFalse(data["cors_allow_all"])
        self.assertNotIn("*", data["allowed_hosts"])

    def test_debug_defaults_to_false(self):
        script = (
            "import django, os, dotenv; "
            "dotenv.load_dotenv = lambda *a, **kw: False; "
            "from django.conf import settings; "
            "print(settings.DEBUG)"
        )
        result = self._run_settings_script(
            script,
            {
                "ENVIRONMENT": "development",
                "SECRET_KEY": "test-dev-secret-key",
            },
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(result.stdout.strip(), "False")
