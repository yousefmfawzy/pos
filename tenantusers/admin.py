from django.contrib import admin
from django.contrib.auth.hashers import make_password

# Register your models here.

from .models import TenantUser , tenRefreshTokenStore,Branch

@admin.register(TenantUser)
class TenantUserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'role', 'is_active')
    search_fields = ('username', 'email')
    list_filter = ('role', 'is_active')
    list_per_page = 20
    
    def save_model(self, request, obj, form, change):
        # If password is being set/changed, hash it using set_password
        if 'password' in form.changed_data:
            password = obj.password
            obj.set_password(password)
        super().save_model(request, obj, form, change)

admin.site.register(tenRefreshTokenStore)
admin.site.register(tenRefreshTokenStore)
admin.site.register(Branch)