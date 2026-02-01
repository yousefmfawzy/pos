from rest_framework import serializers
from .models import Tenant, Domain, Client, Currency, MeasureUnit
import re
from datetime import timedelta, date

from django.conf import settings   #subdomain
from .models import Domain         #subdomain    
from .subdomain_manager import subdomain_manager
from django.db import transaction
import logging
from django_tenants.utils import schema_context, get_public_schema_name



logger = logging.getLogger(__name__)


class CurrencySerializer(serializers.ModelSerializer):
    """Serializer for Currency model."""
    
    class Meta:
        model = Currency
        fields = ['id', 'code', 'name', 'symbol', 'is_active']
        read_only_fields = ['id']
    
    def validate_code(self, value):
        """Validate currency code format."""
        if not value:
            raise serializers.ValidationError("Currency code is required.")
        # Convert to uppercase and remove spaces
        value = value.upper().strip()
        if not re.match(r'^[A-Z]{2,10}$', value):
            raise serializers.ValidationError(
                "Currency code must be 2-10 uppercase letters (e.g., USD, SAR, EUR)."
            )
        return value
    
    def validate_symbol(self, value):
        """Validate currency symbol."""
        if not value:
            raise serializers.ValidationError("Currency symbol is required.")
        if len(value) > 10:
            raise serializers.ValidationError("Currency symbol must be 10 characters or less.")
        return value
    
    def validate(self, attrs):
        """Additional validation."""
        code = attrs.get('code', '').upper().strip()
        with schema_context(get_public_schema_name()):  # Add this
            if self.instance:  # Update case
                if Currency.objects.filter(code=code).exclude(pk=self.instance.pk).exists():
                    raise serializers.ValidationError({"code": "A currency with this code already exists."})
            else:  # Create case
                if Currency.objects.filter(code=code).exists():
                    raise serializers.ValidationError({"code": "A currency with this code already exists."})
        return attrs


class ClientSerializer(serializers.ModelSerializer):

    class Meta:
        model = Client
        fields = [
            'id',
            'tenant',
            'arabic_name',
            'english_name',
            'email',
            'phone',]
    def validate_email(self, value):
        if not re.match(r"[^@]+@[^@]+\.[^@]+", value):
            raise serializers.ValidationError("Invalid email format.")
        return value


class TenantSerializer(serializers.ModelSerializer):
    subdomain_auto_generated = serializers.BooleanField(write_only=True, default=True)
    Currency = serializers.SerializerMethodField()
    currency_code = serializers.CharField(write_only=True, required=False, allow_blank=True)
    currency_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)  # ADD THIS LINE HERE


    class Meta:
        model = Tenant
        fields = [
            "id",
            "arabic_name",
            "english_name",
            "Subscription_Price",
            "Commercial_Record",
            "subdomain",
            "subdomain_auto_generated",
            "Currency",
            "currency_code",
            "currency_id",
            "Start_Date",
            "End_Date",
            "on_trial",
            "image",
            "is_active", 
            "no_users",
            "modules_enabled",
            "Activity_Type",
            "no_branches",
        ]
        extra_kwargs = {
            "arabic_name": {"required": False},
            "subdomain": {"required": False},
            "Commercial_Record": {"required": False},
            "Subscription_Price": {"required": False},
            "Start_Date": {"required": False},
            "End_Date": {"required": False},
        }

    def get_Currency(self, obj):
        """Return Currency as object with id, code, name, and symbol"""
        if obj.Currency:
            return {
                "id": obj.Currency.id,
                "code": obj.Currency.code,
                "name": obj.Currency.name,
                "symbol": obj.Currency.symbol,
                "is_active": obj.Currency.is_active
            }
        return None
    
    def validate_currency_id(self, value):  
        """Validate currency_id and ensure currency exists."""
        if value is not None:
            try:
                with schema_context(get_public_schema_name()):
                    currency = Currency.objects.get(id=value, is_active=True)
            except Currency.DoesNotExist:
                raise serializers.ValidationError(
                    f"Currency with ID '{value}' not found or is inactive."
                )
        return value
    
    def validate_arabic_name(self, value):
        if not re.match(r'^[أ-ي\s]+$', value):
            raise serializers.ValidationError("Arabic name must contain only Arabic characters and spaces.")
        return value
    
    def validate_subdomain(self, value):
        if value and not re.match(r'^[a-z][a-z0-9-]+[a-z0-9]$', value):
            raise serializers.ValidationError(
                "Subdomain must be lowercase, start with a letter, end with alphanumeric, "
                "and contain only letters, numbers, and hyphens."
            )
        return value
    
    def validate_currency_code(self, value):
        """Validate currency code and ensure currency exists."""
        if value:
            value = value.upper().strip()
            try:
                with schema_context(get_public_schema_name()):
                    currency = Currency.objects.get(code=value, is_active=True)
            except Currency.DoesNotExist:
                raise serializers.ValidationError(
                    f"Currency with code '{value}' not found or is inactive."
                )
        return value
    
    def validate (self, attrs):
        request = self.context.get("request")
        is_partial = request and request.method == "PATCH"
        if not is_partial:
            if not attrs.get('arabic_name'):
                raise serializers.ValidationError({"arabic_name": "Arabic name is required."})
            

        if attrs.get('on_trial') == False:
            if not attrs.get('End_Date') and not attrs.get('Start_Date'):
                raise serializers.ValidationError("Start Date and End Date is required.")
        if attrs.get('on_trial') == True:
                attrs['Start_Date'] = attrs.get('Start_Date', date.today())
                attrs['End_Date'] = attrs['Start_Date'] + timedelta(days=14)
        return attrs

    def validate_startdate(self, attrs):
        if attrs['startdate'] < date.today():
            raise serializers.ValidationError("Start date must be in the future or today.")
        return attrs
    
    def validate_enddate(self, attrs):
        if attrs['on_trial'] == False:
            if attrs['enddate'] is None:
                raise serializers.ValidationError("End date is required when not on trial.")
        if attrs['enddate'] < attrs['startdate']:
            raise serializers.ValidationError("End date must be after start date.")
        if attrs['enddate'] < date.today():
            raise serializers.ValidationError("End date must be in the future.")
        if attrs['on_trial'] and (attrs['enddate'] - attrs['startdate']).days > 14:
            raise serializers.ValidationError("Trial period cannot exceed 14 days.")
        return attrs
    
    def create(self, validated_data):
        # Handle currency_code
        currency_code = validated_data.pop('currency_code', None)
        if currency_code:
            currency_code = currency_code.upper().strip()
            try:
                with schema_context(get_public_schema_name()):
                    currency = Currency.objects.get(code=currency_code, is_active=True)
                    validated_data['Currency'] = currency
            except Currency.DoesNotExist:
                # Default to USD if currency not found
                try:
                    with schema_context(get_public_schema_name()):
                        currency = Currency.objects.get(code='USD')
                        validated_data['Currency'] = currency
                except Currency.DoesNotExist:
                    pass
        else:
            # Default to USD if no currency provided
            try:
                with schema_context(get_public_schema_name()):
                        currency = Currency.objects.get(code='USD')
                        validated_data['Currency'] = currency
            except Currency.DoesNotExist:
                pass
        

         # Ensure Currency is set - if still not set, try to get any active currency
        if 'Currency' not in validated_data or validated_data.get('Currency') is None:
            try:
                with schema_context(get_public_schema_name()):
                    currency = Currency.objects.filter(is_active=True).first()
                    if currency:
                        validated_data['Currency'] = currency
            except Exception:
                pass
        # Auto-generate subdomain if requested and not provided
        auto_generate = validated_data.pop('subdomain_auto_generated', True)
        subdomain = validated_data.get('subdomain')
        
        if auto_generate and not subdomain:
            # Generate subdomain from Arabic name
            arabic_name = validated_data.get('arabic_name', '')
            subdomain = subdomain_manager.generate_subdomain_from_name(arabic_name)
            
            # Ensure subdomain is unique
            counter = 1
            original_subdomain = subdomain
            while Tenant.objects.filter(subdomain=subdomain).exists():
                subdomain = f"{original_subdomain}{counter}"
                counter += 1
            
            validated_data['subdomain'] = subdomain
        
        # Set schema_name - this is required by django-tenants
        validated_data["schema_name"] = validated_data['subdomain'].lower()

        tenant = Tenant.objects.create(**validated_data)


        
        
        # Get both domain configurations
        frontend_domain = getattr(settings, 'FRONTEND_DOMAIN', 'almohasseb.com')
        backend_domain = getattr(settings, 'BASE_DOMAIN', 'posback.shop')
        
        # Create domain records for both frontend and backend
        domains_to_create = [
            {
                'domain': f"{tenant.subdomain}.{frontend_domain}",
                'type': 'frontend',
                'is_primary': False
            },
            {
                'domain': f"{tenant.subdomain}.{backend_domain}",
                'type': 'backend',
                'is_primary': True
            }
        ]
        
        try:
            with transaction.atomic():
                for domain_config in domains_to_create:
                    domain_name = domain_config['domain']
                    domain_type = domain_config['type']
                    is_primary = domain_config['is_primary']
                    
                    # Create database domain record
                    if not Domain.objects.filter(domain=domain_name).exists():
                        domain = Domain.objects.create(
                            domain=domain_name,
                            tenant=tenant,
                            is_primary=is_primary
                        )
                        logger.info(f'Serializer: Created {domain_type} domain {domain_name} for tenant {tenant.arabic_name}')
                    else:
                        logger.info(f'Serializer: {domain_type} domain {domain_name} already exists for tenant {tenant.arabic_name}')
                    
                    # Create DNS CNAME record via subdomain manager
                    try:
                        from .dns_manager import get_dns_manager
                        dns_manager = get_dns_manager()
                        if dns_manager:
                            dns_created = dns_manager.create_subdomain_cname(tenant.subdomain, domain_type=domain_type)
                            if dns_created:
                                logger.info(f'Serializer: Created {domain_type} DNS CNAME for {tenant.subdomain}')
                            else:
                                logger.warning(f'Serializer: Failed to create {domain_type} DNS CNAME for {tenant.subdomain}')
                        else:
                            logger.warning('Serializer: DNS manager not configured (API key missing)')
                    except Exception as dns_error:
                        logger.error(f'Serializer: DNS creation error for {domain_type}: {dns_error}')
                        
        except Exception as e:
            logger.error(f'Serializer: Failed to create domains for tenant {tenant.arabic_name}: {e}')
            import traceback
            traceback.print_exc()

        return tenant
    
    
    def update(self, instance, validated_data):
        """Update a tenant and its related branches."""
        # Handle Currency_id (integer) - prioritize this over currency_code
        currency_id = validated_data.pop('currency_id', None)  # Change from 'Currency_id' to 'currency_id'
        if currency_id is not None:
            try:
                with schema_context(get_public_schema_name()):
                    currency = Currency.objects.get(id=currency_id, is_active=True)
                    validated_data['Currency'] = currency
            except Currency.DoesNotExist:
                raise serializers.ValidationError(
                    f"Currency with ID '{currency_id}' not found or is inactive."
                )
        else:
            # Handle currency_code (string) if currency_id not provided
            currency_code = validated_data.pop('currency_code', None)
            if currency_code:
                currency_code = currency_code.upper().strip()
                try:
                    with schema_context(get_public_schema_name()):
                        currency = Currency.objects.get(code=currency_code, is_active=True)
                        validated_data['Currency'] = currency
                except Currency.DoesNotExist:
                    # Default to USD if currency not found
                    try:
                        with schema_context(get_public_schema_name()):
                            currency = Currency.objects.get(code='USD')
                            validated_data['Currency'] = currency
                    except Currency.DoesNotExist:
                        pass
        
        # Remove auto_generate flag if present
        validated_data.pop('subdomain_auto_generated', None)
        
        for attr, value in validated_data.items():
             setattr(instance, attr, value)
        instance.save()
        
        return instance

class DomainSerializer(serializers.ModelSerializer):
    class Meta:
        model = Domain
        fields = "__all__"
    def validate_domain(self, value):
        if not re.match(r'^[a-z0-9-]+(\.[a-z0-9-]+)*$', value):
            raise serializers.ValidationError("Domain must be lowercase and can only contain alphanumeric characters and hyphens.")
        return value




class MeasureUnitSerializer(serializers.ModelSerializer):
    """Serializer for MeasureUnit model."""
    
    class Meta:
        model = MeasureUnit
        fields = ['id', 'name', 'abbreviation', 'is_active']
        read_only_fields = ['id']
    
    def validate_abbreviation(self, value):
        """Validate abbreviation format."""
        if not value:
            raise serializers.ValidationError("Abbreviation is required.")
        # Convert to lowercase and remove spaces
        value = value.lower().strip()
        if len(value) > 50:
            raise serializers.ValidationError("Abbreviation must be 50 characters or less.")
        return value
    
    def validate(self, attrs):
        """Additional validation for abbreviation uniqueness."""
        abbreviation = attrs.get('abbreviation', '').lower().strip()
        if self.instance:  # Update case
            if MeasureUnit.objects.filter(abbreviation=abbreviation).exclude(pk=self.instance.pk).exists():
                raise serializers.ValidationError({"abbreviation": "A measure unit with this abbreviation already exists."})
        else:  # Create case
            if MeasureUnit.objects.filter(abbreviation=abbreviation).exists():
                raise serializers.ValidationError({"abbreviation": "A measure unit with this abbreviation already exists."})
        return attrs





class TenantBySubdomainSerializer(serializers.ModelSerializer):
    """Serializer for retrieving tenant by subdomain with Currency as object"""
    Currency = serializers.SerializerMethodField()
    
    class Meta:
        model = Tenant
        fields = [
            "id",
            "arabic_name",
            "english_name",
            "Subscription_Price",
            "Commercial_Record",
            "subdomain",
            "Currency",
            "Start_Date",
            "End_Date",
            "on_trial",
            "image",
            "is_active",
            "no_users",
            "modules_enabled",
            "Activity_Type",
            "no_branches",
        ]
    
    def get_Currency(self, obj):
        """Return Currency as object with id, name, and code"""
        if obj.Currency:
            return {
                "Currency_id": obj.Currency.id,
                "Currency_name": obj.Currency.name,
                "Currency_code": obj.Currency.code
            }
        return None
