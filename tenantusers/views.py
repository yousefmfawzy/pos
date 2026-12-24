from django.shortcuts import render
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated 
from .models import TenantUser
from . import serializers
from .permissions import IsManager,TenantModulePermission
# from rest_framework_simplejwt.tokens import RefreshToken
from . models import TenantUser, tenRefreshTokenStore
from rest_framework.response import Response
from rest_framework import status, generics,permissions
from django.contrib.auth import authenticate
from rest_framework.decorators import api_view ,permission_classes
from django.contrib.auth.hashers import check_password
from .authentication import TenantJWTAuthentication
from .models import Branch
from tenants.models import Tenant
from django.db import connection
from django_tenants.utils import schema_context
from rest_framework.views import APIView
from django.utils import timezone
from datetime import timedelta

from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.tokens import RefreshToken as JWTRefreshToken
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from sales.records import KeepRecordsMixin
from .tokens import tenant_refresh_token, token_matches_current_schema











# Create your views here.
# manager views


# ----------------------(jwt_tokens)-------------------------------------------------
# views.py

def get_tokens_for_user(user):
    refresh = tenant_refresh_token(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }
#-----------------------------------(login)-------------------------------------------------------



GRACE_DAYS = 4  # tweak as you like

def _tenant_expiry_state(tenant):
    """
    Returns a dict describing tenant expiry state.
    {
      "has_end": bool,
      "today": date,
      "end_date": date|None,
      "days_until": int|None,   # positive => days left, 0 => today, negative => days overdue
      "expired": bool,
      "in_grace": bool
    }
    """
    today = timezone.localdate()
    end_date = getattr(tenant, "End_Date", None)
    if not end_date:
        return {"has_end": False, "today": today, "end_date": None, "days_until": None,
                "expired": False, "in_grace": False}
    days_until = (end_date - today).days
    expired = days_until < 0
    in_grace = (0 <= days_until <= GRACE_DAYS)
    return {
        "has_end": True,
        "today": today,
        "end_date": end_date,
        "days_until": days_until,
        "expired": expired,
        "in_grace": in_grace,
    }

@api_view(["POST"])
def login(request):
    email = request.data.get("email")
    password = request.data.get("password")
    
    # Add debug logging
    import logging
    from django.db import connection
    logger = logging.getLogger(__name__)
    logger.info(f"Login attempt for email: {email}")
    logger.info(f"Current schema: {connection.schema_name}")
    logger.info(f"Tenant: {getattr(request, 'tenant', None)}")

    if not email or not password:
        return Response({"detail": "Email and password required", "code": "BAD_REQUEST"},
                        status=status.HTTP_400_BAD_REQUEST)

    try:
        user = TenantUser.objects.get(email=email)
        logger.info(f"User found: {user.email}, ID: {user.id}")
        # Log password hash info (first 20 chars for security)
        logger.info(f"Stored password hash prefix: {user.password[:20] if user.password else 'None'}")
        logger.info(f"Password is hashed: {user.password.startswith(('pbkdf2_', 'argon2$', 'bcrypt$', 'scrypt$')) if user.password else False}")
    except TenantUser.DoesNotExist:
        logger.warning(f"User not found for email: {email} in schema: {connection.schema_name}")
        return Response({"detail": "Invalid credentials", "code": "INVALID_CREDENTIALS"},
                        status=status.HTTP_401_UNAUTHORIZED)

    # TENANT EXPIRY CHECK
    tenant = getattr(request, "tenant", None)
    if tenant:
        st = _tenant_expiry_state(tenant)

        if st["has_end"]:
            if st["expired"]:
                # wipe any existing refresh tokens for safety
                tenRefreshTokenStore.objects.filter(user=user).delete()
                return Response(
                    {
                        "detail": "Tenant subscription has expired.",
                        "code": "TENANT_EXPIRED",
                        "end_date": st["end_date"].isoformat(),
                        "days_overdue": abs(st["days_until"]),
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            if st["in_grace"]:
                # Optional: include a soft warning the client can surface in UI
                # (Still allow login)
                request._tenant_grace_meta = {
                    "will_expire_in_days": st["days_until"],
                    "end_date": st["end_date"].isoformat(),
                }

    # PASSWORD CHECK
    password_check_result = check_password(password, user.password)
    logger.info(f"Password check result: {password_check_result}")
    if not password_check_result:
        logger.warning(f"Password check failed for user: {user.email}")
        return Response({"detail": "Invalid credentials", "code": "INVALID_CREDENTIALS"},
                        status=status.HTTP_401_UNAUTHORIZED)

    token = get_tokens_for_user(user)

    # One-refresh-token policy
    tenRefreshTokenStore.objects.filter(user=user).delete()
    tenRefreshTokenStore.objects.create(user=user, token=token["refresh"])

    body = {
        "role": user.role,
        "token": token,
        "msg": "User login successful",
    }
    # Attach grace warning if present
    grace = getattr(request, "_tenant_grace_meta", None)
    if grace:
        body["subscription_warning"] = {
            "message": "Tenant subscription will expire soon.",
            **grace,
            "code": "TENANT_EXPIRY_SOON",
        }

    return Response(body, status=status.HTTP_200_OK)



@api_view(["POST"])
@permission_classes([AllowAny])
def token_refresh(request):
    """
    Exchange a valid refresh token for a new access token.
    Request body: {"refresh": "<refresh_token>"}
    """
    refresh_token = request.data.get("refresh")

    if not refresh_token:
        return Response(
            {"detail": "Refresh token is required", "code": "MISSING_REFRESH"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        token = JWTRefreshToken(refresh_token)
    except (TokenError, InvalidToken) as e:
        return Response(
            {"detail": "Invalid or expired refresh token", "code": "INVALID_REFRESH"},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if not token_matches_current_schema(token):
        return Response(
            {"detail": "Refresh token was not issued for this tenant", "code": "WRONG_TENANT"},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    # Optional: enforce one-refresh-token policy - verify token exists in store
    user_id = token.payload.get("user_id")
    if not tenRefreshTokenStore.objects.filter(user_id=user_id, token=refresh_token).exists():
        return Response(
            {"detail": "Refresh token not found or revoked", "code": "TOKEN_REVOKED"},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    # Tenant expiry check (optional but recommended)
    tenant = getattr(request, "tenant", None)
    if tenant:
        st = _tenant_expiry_state(tenant)
        if st["has_end"] and st["expired"]:
            tenRefreshTokenStore.objects.filter(user_id=user_id).delete()
            return Response(
                {
                    "detail": "Tenant subscription has expired.",
                    "code": "TENANT_EXPIRED",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

    # Return new access token
    return Response(
        {"access": str(token.access_token)},
        status=status.HTTP_200_OK,
    )




#---------------------------------------------------------------------------------------------
class TenantUsercreatelistView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = TenantUser.objects.all()
    serializer_class = serializers.AddTenantUserSerializer
    def perform_create(self, serializer):
        current_schema = connection.schema_name
        with schema_context('public'):
            try:
                tenant = Tenant.objects.get(schema_name=current_schema)
            except Tenant.DoesNotExist:
                raise ValueError("Tenant not found")  # DRF will convert to 500 unless you handle

            if tenant.no_users <= 0:
                # raise DRF validation error for a clean 400
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"error": "Number of users exceeded"})
            user_role = serializer.validated_data.get("role")
            if user_role not in ["Manager", "Seller"]:  # Manager و Seller دائمًا مسموح لهم
                role_map = {
                    "kitchen": "kitchen",
                    "Delivery": "Delivery"
                }
                module_key = role_map.get(user_role)
                if module_key and not tenant.modules_enabled.get(module_key, False):
                    raise ValidationError({
                        "role": f"Tenant does not allow adding users with role '{user_role}'."
                    })
            tenant.no_users -= 1
            tenant.save(update_fields=["no_users"])

        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(),TenantModulePermission()]
        # Creating a user uses the tenant's user quota: Managers only.
        return [IsAuthenticated(), IsManager()]
#-------------------------------------(update , delete users)-------------------------------------------------------------------
    
class TenantUserDetailView(KeepRecordsMixin, generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = TenantUser.objects.all()
    serializer_class = serializers.TenantUserSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def perform_destroy(self, serializer):
        current_schema = connection.schema_name
        with schema_context('public'):
            try:
                tenant = Tenant.objects.get(schema_name=current_schema)
            except Tenant.DoesNotExist:
                raise ValueError("Tenant not found")  # DRF will convert to 500 unless you handle

            # when deleting, free up a slot
            tenant.no_users += 1
            tenant.save(update_fields=["no_users"])

        serializer.delete()  # <-- not save(), call delete to actually delete the object
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()
    

  
    
#-------------------------------------(create , list branches)-------------------------------------------------------------------
    
class BranchCreateListView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Branch.objects.all()
    serializer_class = serializers.BranchSerializer
    permission_classes = [IsAuthenticated, IsManager]

    def perform_create(self, serializer):
        current_schema = connection.schema_name
        with schema_context('public'):
            try:
                tenant = Tenant.objects.get(schema_name=current_schema)
            except Tenant.DoesNotExist:
                raise ValueError("Tenant not found")  # DRF will convert to 500 unless you handle

            if tenant.no_branches <= 0:
                # raise DRF validation error for a clean 400
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"error": "Number of branches exceeded"})

            tenant.no_branches -= 1
            tenant.save(update_fields=["no_branches"])

        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), IsManager()]
        return super().get_permissions()
#-------------------------------------(update , delete branches)-------------------------------------------------------------------

class branchDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Branch.objects.all()
    serializer_class = serializers.BranchSerializer
    permission_classes = [IsAuthenticated, IsManager]
    def perform_destroy(self, serializer):
        current_schema = connection.schema_name
        with schema_context('public'):
            try:
                tenant = Tenant.objects.get(schema_name=current_schema)
            except Tenant.DoesNotExist:
                raise ValueError("Tenant not found")  # DRF will convert to 500 unless you handle

            # when deleting, free up a slot
            tenant.no_branches += 1
            tenant.save(update_fields=["no_branches"])

        serializer.delete()  # <-- not save(), call delete to actually delete the object

    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(), IsManager()]
        return super().get_permissions()

#-------------------------------------------------------------------------------------------------------
#-------------------------------------------------------------------------------------------------------
#-------------------------------------------------------------------------------------------------------
#-------------------------------------(seller and manager)-------------------------------------------------------------------                                                
