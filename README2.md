# 🏗️ SaaS Client Management API

This module provides a set of API endpoints to manage **clients** across **multi-tenant schemas** in a Django-based SaaS platform using **django-tenants**.

---

## 🚀 Features

- Create a new client within a specific tenant schema  
- Retrieve all clients for a tenant  
- Retrieve a single client  
- Update client details  
- Delete a client  
- Schema-based isolation using `schema_context`  
- Admin-only access for management actions  

---

## ⚙️ Requirements

- **Python 3.9+**
- **Django 4.x+**
- **Django REST Framework**
- **django-tenants** or **django-tenant-schemas**

---

## 🧩 API Endpoints

All endpoints require a `schema` parameter (either in `body` or `query_params`) to identify the tenant schema.

---

### **1️⃣ Create Client**
**POST** `/api/clients/create/`

Creates a new client in the specified tenant schema.

#### Request Body:
```json
{
  "schema": "tenant1",
  "arabic_name": "عميل جديد",
  "english_name": "New Client",
  "email": "client@example.com",
  "phone": "+201234567890"
}

Example Response
{
  "status": "created",
  "id": 3
}

2️⃣ List All Clients

GET /api/clients/?schema=tenant1

Retrieve all clients for a given tenant.

Example Response
[
  {
    "id": 1,
    "arabic_name": "عميل 1",
    "english_name": "Client 1",
    "email": "client1@example.com",
    "phone": "0123456789"
  },
  {
    "id": 2,
    "arabic_name": "عميل 2",
    "english_name": "Client 2",
    "email": "client2@example.com",
    "phone": "01122334455"
  }
]

3️⃣ Retrieve One Client

GET /api/clients/<user_id>/?schema=tenant1

Retrieve details of a specific client by ID.

Example Response
{
  "id": 1,
  "arabic_name": "عميل 1",
  "english_name": "Client 1",
  "email": "client1@example.com",
  "phone": "0123456789"
}

4️⃣ Update Client

PUT or PATCH /api/clients/<user_id>/?schema=tenant1

Update an existing client’s information (full or partial).

Example Request Body
{
  "english_name": "Updated Client Name",
  "email": "updated@example.com"
}

Example Response
{
  "id": 1,
  "arabic_name": "عميل 1",
  "english_name": "Updated Client Name",
  "email": "updated@example.com",
  "phone": "0123456789"
}

5️⃣ Delete Client

DELETE /api/clients/<user_id>/?schema=tenant1

Delete a client from the tenant schema.

Example Response
{
  "message": "client deleted successfully"
}

🔐 Permissions

All endpoints are protected by Django REST Framework’s IsAdminUser permission class,
meaning only superusers or SaaS admins can access them.

🧠 Implementation Details

Uses django-tenants's schema_context to dynamically switch schemas.

Tenant information is stored in the public schema.

Client data resides within each tenant’s own schema.

Each Client record is linked to its tenant via a tenant_id.

Includes error handling for:

Invalid schema names

Missing clients

🧾 Example Flow

The SaaS admin sends a request specifying a tenant schema (e.g., tenant1).

The system checks the tenant’s existence in the public schema.

The API performs the CRUD operation inside that tenant schema.

🧰 Tech Stack
Component	Technology
Backend Framework	Django REST Framework
Multi-tenancy	django-tenants
Database	PostgreSQL
Language	Python 3.x
📁 File Overview
views.py
│
├── CreateClientFromSaaS     # POST: Create client in specific tenant schema
├── list_Clients              # GET: List all clients
├── retrive_one_client        # GET: Retrieve one client
├── update_Clients            # PUT/PATCH: Update client details
└── delete_Client             # DELETE: Remove client

🧪 Example cURL Commands
Create a New Client
curl -X POST http://localhost:8000/api/clients/create/ \
  -H "Content-Type: application/json" \
  -d '{"schema":"tenant1","arabic_name":"عميل","english_name":"Client","email":"client@example.com","phone":"0100000000"}'

List All Clients
curl -X GET "http://localhost:8000/api/clients/?schema=tenant1"

Retrieve One Client
curl -X GET "http://localhost:8000/api/clients/1/?schema=tenant1"

Update a Client
curl -X PATCH "http://localhost:8000/api/clients/1/update/?schema=tenant1" \
  -H "Content-Type: application/json" \
  -d '{"english_name":"Updated Name"}'

Delete a Client
curl -X DELETE "http://localhost:8000/api/clients/1/delete/?schema=tenant1"

🗺️ URL Configuration Example

Add the following routes to your urls.py file:

from django.urls import path
from . import views

urlpatterns = [
    path("clients/create/", views.CreateClientFromSaaS.as_view(), name="create-client"),
    path("clients/", views.list_Clients, name="list-clients"),
    path("clients/<int:user_id>/", views.retrive_one_client, name="retrieve-client"),
    path("clients/<int:user_id>/update/", views.update_Clients, name="update-client"),
    path("clients/<int:user_id>/delete/", views.delete_Client, name="delete-client"),
]

✅ Author

Yara Harby
💡 Multi-tenant client management endpoints for Django SaaS using schema-based isolation.
