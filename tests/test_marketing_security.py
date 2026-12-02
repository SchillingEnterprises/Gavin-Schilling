"""Source-level guardrails for the legacy marketing/payroll Django project."""
from pathlib import Path
import ast
import os
import re
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "Business/Marketing/gavin_schilling_marketing"
SETTINGS = (APP / "gavin_schilling_marketing/settings.py").read_text(encoding="utf-8")
CREDENTIALS = (APP / "gavin_schilling_marketing/credentials.py").read_text(encoding="utf-8")
SSN_VIEW = (APP / "payroll/views.py").read_text(encoding="utf-8")


class MarketingSecurityTests(unittest.TestCase):
    def load_boolean_parser(self):
        tree = ast.parse(SETTINGS)
        function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "env_bool"
        )
        module = ast.Module(body=[function], type_ignores=[])
        namespace = {"os": os, "ImproperlyConfigured": ValueError}
        exec(compile(module, str(APP / "gavin_schilling_marketing/settings.py"), "exec"), namespace)
        return namespace["env_bool"]

    def test_invalid_boolean_environment_value_fails_closed(self):
        parser = self.load_boolean_parser()
        with patch.dict(os.environ, {"DJANGO_DEBUG": "tru"}):
            with self.assertRaisesRegex(ValueError, "DJANGO_DEBUG must be an explicit boolean value"):
                parser("DJANGO_DEBUG", False)

    def test_explicit_false_boolean_environment_values_are_supported(self):
        parser = self.load_boolean_parser()
        for value in ("0", "false", "no", "off"):
            with self.subTest(value=value), patch.dict(os.environ, {"DJANGO_DEBUG": value}):
                self.assertIs(parser("DJANGO_DEBUG", True), False)

    def load_secret_key_settings(self, secret_key):
        """Execute only the real SECRET_KEY settings statements without Django."""
        tree = ast.parse(SETTINGS)
        selected = []
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "SECRET_KEY"
                for target in node.targets
            ):
                selected.append(node)
            elif isinstance(node, ast.If) and any(
                isinstance(child, ast.Name) and child.id == "SECRET_KEY"
                for child in ast.walk(node.test)
            ):
                selected.append(node)

        namespace = {"os": os, "ImproperlyConfigured": ValueError}
        module = ast.Module(body=selected, type_ignores=[])
        ast.fix_missing_locations(module)
        with patch.dict(os.environ, {"DJANGO_SECRET_KEY": secret_key}):
            exec(compile(module, str(APP / "gavin_schilling_marketing/settings.py"), "exec"), namespace)
        return namespace["SECRET_KEY"]

    def test_secret_and_debug_are_environment_driven(self):
        self.assertIn('os.environ.get("DJANGO_SECRET_KEY")', SETTINGS)
        self.assertIn('len(SECRET_KEY) < 50', SETTINGS)
        self.assertIn('len(set(SECRET_KEY)) < 5', SETTINGS)
        self.assertIn('DEBUG = env_bool("DJANGO_DEBUG", False)', SETTINGS)
        self.assertNotRegex(SETTINGS, r"(?m)^SECRET_KEY\s*=\s*['\"]")

    def test_short_and_low_diversity_signing_keys_fail_closed(self):
        weak_keys = (
            ("short-secret", "at least 50 characters"),
            (("A" * 59) + "b", "5 distinct characters"),
        )
        for weak_key, expected_message in weak_keys:
            with self.subTest(key=weak_key[:8]):
                with self.assertRaisesRegex(ValueError, expected_message):
                    self.load_secret_key_settings(weak_key)

    def test_valid_high_diversity_signing_key_is_accepted(self):
        valid_key = "test-only-marketing-key-with-at-least-fifty-characters-and-varied-alphabet"
        self.assertEqual(self.load_secret_key_settings(valid_key), valid_key)

    def test_hosts_and_https_security_are_configured(self):
        for item in (
            "DJANGO_ALLOWED_HOSTS",
            "DJANGO_CSRF_TRUSTED_ORIGINS",
            "SECURE_SSL_REDIRECT",
            "SESSION_COOKIE_SECURE",
            "CSRF_COOKIE_SECURE",
            "SECURE_CONTENT_TYPE_NOSNIFF",
            "X_FRAME_OPTIONS",
        ):
            with self.subTest(item=item):
                self.assertIn(item, SETTINGS)

    def load_database_configuration(self, debug, environment):
        """Execute the real database policy helper without loading Django."""
        tree = ast.parse(SETTINGS)
        function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "database_configuration"
        )
        module = ast.Module(body=[function], type_ignores=[])
        namespace = {"ImproperlyConfigured": ValueError}
        exec(
            compile(module, str(APP / "gavin_schilling_marketing/settings.py"), "exec"),
            namespace,
        )
        return namespace["database_configuration"](debug, environment, ROOT)

    def test_database_path_is_environment_configurable_for_isolated_ci(self):
        database = self.load_database_configuration(
            True, {"DJANGO_DB_NAME": "/tmp/gavin-marketing-test.sqlite3"}
        )
        self.assertEqual(database["default"]["ENGINE"], "django.db.backends.sqlite3")
        self.assertEqual(database["default"]["NAME"], "/tmp/gavin-marketing-test.sqlite3")
        self.assertEqual(database["default"]["OPTIONS"], {"timeout": 20})

    def test_sqlite_is_rejected_when_debug_is_disabled(self):
        with self.assertRaisesRegex(
            ValueError, "DJANGO_DB_ENGINE=postgresql.*required when DJANGO_DEBUG is false"
        ):
            self.load_database_configuration(False, {})

    def test_production_postgresql_requires_connection_values_and_verified_tls(self):
        base = {
            "DJANGO_DB_ENGINE": "postgresql",
            "DJANGO_DB_NAME": "marketing_test",
            "DJANGO_DB_USER": "ci_user",
            "DJANGO_DB_PASSWORD": "test-only-password",
            "DJANGO_DB_HOST": "db.example.test",
        }
        database = self.load_database_configuration(False, base)["default"]
        self.assertEqual(database["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(database["NAME"], "marketing_test")
        self.assertEqual(database["PORT"], "5432")
        self.assertEqual(database["CONN_MAX_AGE"], 60)
        self.assertTrue(database["CONN_HEALTH_CHECKS"])
        self.assertEqual(database["OPTIONS"], {"sslmode": "verify-full"})

        custom_tls = self.load_database_configuration(
            False,
            {
                **base,
                "DJANGO_DB_PORT": "6432",
                "DJANGO_DB_SSLMODE": "verify-ca",
                "DJANGO_DB_SSLROOTCERT": "/etc/ssl/certs/managed-db-ca.pem",
                "DJANGO_DB_CONN_MAX_AGE": "120",
            },
        )["default"]
        self.assertEqual(custom_tls["PORT"], "6432")
        self.assertEqual(custom_tls["CONN_MAX_AGE"], 120)
        self.assertEqual(
            custom_tls["OPTIONS"],
            {
                "sslmode": "verify-ca",
                "sslrootcert": "/etc/ssl/certs/managed-db-ca.pem",
            },
        )

        for missing_name in ("DJANGO_DB_NAME", "DJANGO_DB_USER", "DJANGO_DB_PASSWORD", "DJANGO_DB_HOST"):
            with self.subTest(missing=missing_name):
                missing = {**base}
                del missing[missing_name]
                with self.assertRaisesRegex(ValueError, missing_name):
                    self.load_database_configuration(False, missing)

    def test_production_database_rejects_unverified_tls_invalid_ports_and_engines(self):
        base = {
            "DJANGO_DB_ENGINE": "postgresql",
            "DJANGO_DB_NAME": "marketing_test",
            "DJANGO_DB_USER": "ci_user",
            "DJANGO_DB_PASSWORD": "test-only-password",
            "DJANGO_DB_HOST": "db.example.test",
        }
        for invalid in (
            {"DJANGO_DB_SSLMODE": "disable"},
            {"DJANGO_DB_SSLMODE": "prefer"},
            {"DJANGO_DB_SSLMODE": "require"},
            {"DJANGO_DB_PORT": "not-a-port"},
            {"DJANGO_DB_PORT": "70000"},
            {"DJANGO_DB_PORT": "0"},
            {"DJANGO_DB_CONN_MAX_AGE": "-1"},
            {"DJANGO_DB_CONN_MAX_AGE": "3601"},
            {"DJANGO_DB_ENGINE": "mysql"},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.load_database_configuration(False, {**base, **invalid})

    def test_production_security_workflow_checks_security_tags_without_connecting_to_database(self):
        workflow = (
            ROOT / ".github" / "workflows" / "marketing-security.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("DJANGO_DB_ENGINE: postgresql", workflow)
        self.assertIn("DJANGO_DB_SSLMODE: verify-full", workflow)
        self.assertIn("check --deploy --tag security --fail-level ERROR", workflow)

    def test_google_key_comes_from_environment(self):
        self.assertIn('os.environ.get("GOOGLE_API_KEY", "")', CREDENTIALS)
        self.assertNotRegex(CREDENTIALS, r"AIza[0-9A-Za-z_-]{20,}")

    def test_sensitive_intake_is_disabled_without_parsing_post_data(self):
        self.assertIn("HttpResponseGone", SSN_VIEW)
        self.assertNotIn("request.POST", SSN_VIEW)
        self.assertNotIn("SocialSecurityNumberForm", SSN_VIEW)

    def test_legacy_payroll_app_is_not_loaded(self):
        self.assertNotIn("payroll.apps.PayrollConfig", SETTINGS)
        urls = (APP / "gavin_schilling_marketing/urls.py").read_text(encoding="utf-8")
        self.assertNotIn("payroll.urls", urls)

    def test_employee_ssn_field_is_non_editable_and_not_admin_registered(self):
        models = (APP / "website/models.py").read_text(encoding="utf-8")
        admin = (APP / "website/admin.py").read_text(encoding="utf-8")
        self.assertIn("USSocialSecurityNumberField(blank=True, null=True, editable=False)", models)
        self.assertNotIn("Employee", admin)

    def test_ssn_non_editable_migration_preserves_the_column(self):
        migration = (APP / "website/migrations/0002_employee_ssn_non_editable.py").read_text(encoding="utf-8")
        self.assertIn('name="social_security_number"', migration)
        self.assertIn("editable=False", migration)
        self.assertNotIn("RunPython", migration)
        self.assertNotIn("DeleteModel", migration)

    def test_legacy_payroll_dependencies_are_not_installed(self):
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
        self.assertIn("django-localflavor==5.1", requirements)
        self.assertNotIn("django-localflavor-us", requirements)
        self.assertNotIn("django-phonenumbers", requirements)

    def test_marketing_ci_uses_supported_python(self):
        workflow = (ROOT / ".github" / "workflows" / "marketing-security.yml").read_text(encoding="utf-8")
        self.assertIn('python-version: "3.12"', workflow)
        self.assertNotIn('python-version: "3.10"', workflow)

    def test_security_documents_match_the_current_runtime_baseline(self):
        root_policy = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        app_policy = (APP / "SECURITY.md").read_text(encoding="utf-8")
        for policy in (root_policy, app_policy):
            with self.subTest(policy="security documentation"):
                self.assertIn("Django 6.1.3", policy)
                self.assertNotIn("Django 5.2.19", policy)
                self.assertIn("Python 3.12", policy)
                self.assertNotIn("Django 4.1", policy)
                self.assertNotIn("Python 3.10", policy)
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn("Django==6.1.3", requirements)
        self.assertIn("issues/21", root_policy)
        self.assertIn("issues/21", app_policy)

    def test_local_environment_template_contains_only_placeholders(self):
        template = (APP / ".env.example").read_text(encoding="utf-8")
        self.assertIn("DJANGO_SECRET_KEY=\n", template)
        self.assertIn("secrets.token_urlsafe(64)", template)
        self.assertNotRegex(template, r"AIza[0-9A-Za-z_-]{20,}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
