from rest_framework import serializers
from .models import Tenant, Domain, Client
import re
from datetime import timedelta, date

from django.conf import settings   #subdomain
from .models import Domain         #subdomain    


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


    class Meta:
        model = Tenant
        fields = [
            "id",
            "arabic_name",
            "english_name",
            "Commercial_Record",
            "subdomain",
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
        if not re.match(r'^[a-z][a-z0-9_]+$', value):
            raise serializers.ValidationError(
                "Subdomain must be lowercase, alphanumeric or underscores only, and must not start with a number."
            )
        return value
    def validate (self, attrs):
        request = self.context.get("request")
        is_partial = request and request.method == "PATCH"
        if not is_partial:
            if not attrs.get('arabic_name'):
                raise serializers.ValidationError({"arabic_name": "Arabic name is required."})
            if not attrs.get('subdomain'):
                raise serializers.ValidationError({"subdomain": "Subdomain is required."})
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

        subdomain = validated_data.get("subdomain")
        
        # Set schema_name - this is required by django-tenants
        # The schema_name should be the same as subdomain for simplicity
        validated_data["schema_name"] = subdomain.lower()

        tenant = Tenant.objects.create(**validated_data)
        
        # The domain will be created automatically by the signal
        # But let's also ensure it exists for immediate use
        
        
        base_domain = getattr(settings, 'BASE_DOMAIN', 'detalls-sa.com')
        domain_name = f"{subdomain}.{base_domain}"
        
        if not Domain.objects.filter(domain=domain_name).exists():
            Domain.objects.create(
                domain=domain_name,
                tenant=tenant,
                is_primary=True
            )

        return tenant
    
    def update(self, instance, validated_data):
        """Update a tenant and its related branches."""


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