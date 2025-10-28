from rest_framework import serializers
from .models import Tenant, Domain, Client
import re
from datetime import timedelta, date

from django.conf import settings   #subdomain
from .models import Domain         #subdomain    
from .subdomain_manager import subdomain_manager
from django.db import transaction
import logging

logger = logging.getLogger(__name__)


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
    # def validate_phone(self, value):
    #     if not re.match(r"^\+?[0-9\s-]+$", value):
    #         raise serializers.ValidationError("Phone number must contain only digits, spaces, hyphens, and an optional leading +.")
    #     return value


        

class TenantSerializer(serializers.ModelSerializer):
    subdomain_auto_generated = serializers.BooleanField(write_only=True, default=True)


    class Meta:
        model = Tenant
        fields = [
            "id",
            "arabic_name",
            "english_name",
            "Commercial_Record",
            "subdomain",
            "subdomain_auto_generated",
            "Subscription_Price",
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
        extra_kwargs = {
            "arabic_name": {"required": False},
            "subdomain": {"required": False},
            "Commercial_Record": {"required": False},
            "Subscription_Price": {"required": False},
            "Start_Date": {"required": False},
            "End_Date": {"required": False},
        }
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
    def validate (self, attrs):
        request = self.context.get("request")
        is_partial = request and request.method == "PATCH"
        if not is_partial:
            if not attrs.get('arabic_name'):
                raise serializers.ValidationError({"arabic_name": "Arabic name is required."})
            if not attrs.get('Commercial_Record'):
                raise serializers.ValidationError({"Commercial_Record": "Commercial Record is required."})
            if not attrs.get('Subscription_Price'):
                raise serializers.ValidationError({"Subscription_Price": "Subscription Price is required."})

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
        if attrs['enddate'] < attrs['startdate']:
            raise serializers.ValidationError("End date must be after start date.")
        if attrs['enddate'] < date.today():
            raise serializers.ValidationError("End date must be in the future.")
        if attrs['on_trial'] and (attrs['enddate'] - attrs['startdate']).days > 14:
            raise serializers.ValidationError("Trial period cannot exceed 14 days.")
        return attrs
        
    def create(self, validated_data):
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