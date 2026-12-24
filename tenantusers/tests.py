"""Regression tests for tenant user creation. Need PostgreSQL (django-tenants)."""
import io
import logging

from sales.tests import TenantAPITestCase
from tenantusers.models import TenantUser


class TenantUserCreateTests(TenantAPITestCase):
    path = "/tenuser/tenantusers/"
    payload = {
        "email": "new.seller@example.com",
        "username": "newseller",
        "role": "Seller",
        "password": "pw-12345",
    }

    def test_create_requires_authentication(self):
        response = self.post_json(self.path, self.payload)
        self.assertEqual(response.status_code, 401)
        self.assertFalse(TenantUser.objects.filter(email=self.payload["email"]).exists())

    def test_seller_cannot_create_users(self):
        seller = self.make_user("seller", "Seller")
        response = self.post_json(self.path, self.payload, **self.auth_header(seller))
        self.assertEqual(response.status_code, 403)

    def test_manager_can_create_users(self):
        response = self.post_json(self.path, self.payload, **self.auth_header(self.manager))
        self.assertEqual(response.status_code, 201)
        self.assertTrue(TenantUser.objects.filter(email=self.payload["email"]).exists())


class TenantBoundTokenTests(TenantAPITestCase):
    path = "/tenuser/tenantusers/"

    def test_token_from_another_tenant_is_rejected(self):
        response = self.client.get(
            self.path, **self.auth_header(self.manager, schema_name="other_tenant")
        )
        self.assertEqual(response.status_code, 401)

    def test_token_without_tenant_claim_is_rejected(self):
        response = self.client.get(self.path, **self.unbound_auth_header(self.manager))
        self.assertEqual(response.status_code, 401)

    def test_token_from_this_tenant_is_accepted(self):
        response = self.client.get(self.path, **self.auth_header(self.manager))
        self.assertEqual(response.status_code, 200)

    def test_login_issues_tokens_bound_to_this_tenant(self):
        from rest_framework_simplejwt.tokens import AccessToken

        from tenantusers.tokens import TENANT_CLAIM
        from tenantusers.views import get_tokens_for_user

        tokens = get_tokens_for_user(self.manager)
        self.assertEqual(AccessToken(tokens["access"])[TENANT_CLAIM], self.tenant.schema_name)

    def test_refresh_from_another_tenant_is_rejected(self):
        from tenantusers.models import tenRefreshTokenStore
        from tenantusers.tokens import tenant_refresh_token

        refresh = str(tenant_refresh_token(self.manager, "other_tenant"))
        tenRefreshTokenStore.objects.create(user=self.manager, token=refresh)
        response = self.post_json("/tenuser/token/refresh/", {"refresh": refresh})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "WRONG_TENANT")


class SaasTokenTests(TenantAPITestCase):
    def test_saas_authentication_rejects_tenant_tokens(self):
        from rest_framework_simplejwt.exceptions import InvalidToken

        from custom_auth.authentication import SaasJWTAuthentication
        from tenantusers.tokens import tenant_refresh_token

        access = tenant_refresh_token(self.manager, self.tenant.schema_name).access_token
        with self.assertRaises(InvalidToken):
            SaasJWTAuthentication().get_user(access)


class LoginLoggingTests(TenantAPITestCase):
    path = "/tenuser/login/"

    def capture_root_logs(self):
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setLevel(logging.DEBUG)
        root = logging.getLogger()
        previous_level = root.level
        root.setLevel(logging.DEBUG)
        root.addHandler(handler)
        return stream, root, handler, previous_level

    def test_login_does_not_log_password_or_hash(self):
        password = "pw-secret-login-test"
        self.manager.set_password(password)
        self.manager.save(update_fields=["password"])
        hash_prefix = self.manager.password[:10]

        for label, attempt, expected_status in (
            ("success", password, 200),
            ("failure", "pw-wrong-login-test", 401),
        ):
            with self.subTest(login=label):
                stream, root, handler, previous_level = self.capture_root_logs()
                try:
                    response = self.post_json(
                        self.path, {"email": self.manager.email, "password": attempt}
                    )
                finally:
                    root.removeHandler(handler)
                    root.setLevel(previous_level)

                self.assertEqual(response.status_code, expected_status)
                logged = stream.getvalue()
                self.assertNotIn(attempt, logged)
                self.assertNotIn(password, logged)
                self.assertNotIn(hash_prefix, logged)

