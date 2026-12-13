"""Regression tests for tenant user creation. Need PostgreSQL (django-tenants)."""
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
