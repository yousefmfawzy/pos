"""Tests for the SaaS admin API on the public schema. Need PostgreSQL (django-tenants)."""
import json

from django.db import connection
from django.test import Client as HttpClient
from rest_framework_simplejwt.tokens import RefreshToken

from custom_auth.models import SaasUser
from sales.models import Order
from sales.tests import TenantAPITestCase
from tenants.models import Tenant
from tenantusers.models import TenantUser


class SaasTenantUserTests(TenantAPITestCase):
    add_path = "/api/saas/addtenantusers/"
    payload = {
        "username": "added",
        "email": "added@example.com",
        "password": "pw-12345",
        "role": "Manager",
    }

    def setUp(self):
        super().setUp()
        self.admin = SaasUser.objects.create_superuser("admin@example.com", "admin", "pw-12345")

    def send(self, method, path, payload=None, user=None):
        """Call the public site, which answers for any host that is not a shop."""
        extra = {}
        if method != "get":
            extra = {"data": json.dumps(payload or {}), "content_type": "application/json"}
        if user is not None:
            extra["HTTP_AUTHORIZATION"] = f"Bearer {RefreshToken.for_user(user).access_token}"
        try:
            return getattr(HttpClient(HTTP_HOST="localhost"), method)(path, **extra)
        finally:
            connection.set_tenant(self.tenant)

    def slots(self):
        return Tenant.objects.get(pk=self.tenant.pk).no_users

    def add_user(self, **changes):
        payload = {**self.payload, "schema": self.tenant.schema_name, **changes}
        return self.send("post", self.add_path, payload, self.admin)

    def delete_manager(self, user):
        path = f"/api/saas/deletemanagers/{user.id}/?schema={self.tenant.schema_name}"
        return self.send("delete", path, user=self.admin)

    def test_creating_users_and_clients_needs_a_saas_admin(self):
        plain = SaasUser.objects.create_user("plain@example.com", "plain", "pw-12345")
        user = {**self.payload, "schema": self.tenant.schema_name}
        client = {
            "schema": self.tenant.schema_name,
            "arabic_name": "Client",
            "english_name": "Client",
            "email": "client@example.com",
            "phone": "1",
        }
        for path, payload in ((self.add_path, user), ("/ten/addclients/", client)):
            for sender, expected in ((None, 401), (plain, 403)):
                with self.subTest(path=path, expected=expected):
                    self.assertEqual(
                        self.send("post", path, payload, sender).status_code, expected
                    )
        self.assertFalse(TenantUser.objects.filter(email="added@example.com").exists())

    def test_plain_user_cannot_become_admin_or_add_domains(self):
        plain = SaasUser.objects.create_user("plain@example.com", "plain", "pw-12345")
        profile = {"username": "renamed", "is_admin": True}
        response = self.send("put", "/api/saas/updateprofile/", profile, plain)
        self.assertEqual(response.status_code, 200, response.content)
        plain.refresh_from_db()
        self.assertEqual((plain.username, plain.is_admin), ("renamed", False))
        self.assertEqual(self.send("get", "/ten/domains/", user=plain).status_code, 403)
        self.assertEqual(self.send("post", "/ten/domains/", {}, plain).status_code, 403)

    def test_logins_stay_public(self):
        for client, path in (
            (self.client, "/tenuser/login/"),
            (HttpClient(HTTP_HOST="localhost"), "/api/saas/login/"),
        ):
            with self.subTest(path=path):
                response = client.post(path, data="{}", content_type="application/json")
                connection.set_tenant(self.tenant)
                self.assertEqual(response.status_code, 400, response.content)

    def test_quota_follows_created_and_deleted_managers(self):
        start = self.slots()
        created = self.add_user()
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(self.slots(), start - 1)

        repeated = self.add_user()
        self.assertEqual(repeated.status_code, 400)
        self.assertEqual(self.slots(), start - 1)

        user = TenantUser.objects.get(email="added@example.com")
        self.assertTrue(user.check_password("pw-12345"))
        self.assertEqual(self.delete_manager(user).status_code, 204)
        self.assertEqual(self.slots(), start)

        Tenant.objects.filter(pk=self.tenant.pk).update(no_users=0)
        self.assertEqual(self.add_user().status_code, 400)
        self.assertEqual(self.slots(), 0)

    def test_manager_with_sales_is_kept(self):
        Order.objects.create(seller=self.manager, status="completed")
        start = self.slots()
        self.assertEqual(self.delete_manager(self.manager).status_code, 409)
        self.assertEqual(self.slots(), start)
        self.assertTrue(TenantUser.objects.filter(pk=self.manager.pk).exists())

    def test_unknown_shop_and_missing_fields(self):
        self.assertEqual(self.add_user(schema="no_such_shop").status_code, 404)
        self.assertEqual(self.add_user(email="").status_code, 400)
