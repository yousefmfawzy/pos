from django.contrib import admin

# Register your models here.

from .models import TenantUser , tenRefreshTokenStore,Branch

@admin.register(TenantUser)
class TenantUserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'role', 'is_active')
    search_fields = ('username', 'email')
    list_filter = ('role', 'is_active')
    list_per_page = 20
    
    def save_model(self, request, obj, form, change):
        # Check if password was provided in the form data
        if 'password' in form.data:
            password = form.data.get('password')
            # Only hash if password is provided and doesn't look like it's already hashed
            # Django password hashes typically start with algorithm identifiers like pbkdf2_, argon2$, etc.
            if password and not password.startswith(('pbkdf2_', 'argon2$', 'bcrypt$', 'scrypt$')):
                obj.set_password(password)
        super().save_model(request, obj, form, change)

admin.site.register(tenRefreshTokenStore)
admin.site.register(Branch)