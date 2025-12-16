from django.core.management.base import BaseCommand
from django.conf import settings
from tenants.models import Tenant, Domain
from django_tenants.utils import schema_context, get_public_schema_name
import os
import json

# #region agent log
log_path = r'd:\projects\pos\.cursor\debug.log'
with open(log_path, 'a', encoding='utf-8') as f:
    f.write(json.dumps({
        'sessionId': 'debug-session',
        'runId': 'run1',
        'hypothesisId': 'A',
        'location': 'debug_domain_issue.py:start',
        'message': 'Starting domain debug check',
        'data': {},
        'timestamp': int(__import__('time').time() * 1000)
    }) + '\n')
# #endregion

class Command(BaseCommand):
    help = 'Debug domain resolution issue for public tenant'

    def handle(self, *args, **options):
        # #region agent log
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({
                'sessionId': 'debug-session',
                'runId': 'run1',
                'hypothesisId': 'A',
                'location': 'debug_domain_issue.py:handle',
                'message': 'Command handle called',
                'data': {},
                'timestamp': int(__import__('time').time() * 1000)
            }) + '\n')
        # #endregion
        
        self.stdout.write('=' * 60)
        self.stdout.write('Domain Resolution Debug')
        self.stdout.write('=' * 60)
        
        # Check environment variables
        env_from_os = os.environ.get('ENVIRONMENT', 'NOT SET')
        # #region agent log
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({
                'sessionId': 'debug-session',
                'runId': 'run1',
                'hypothesisId': 'A',
                'location': 'debug_domain_issue.py:env_check',
                'message': 'ENVIRONMENT from os.environ',
                'data': {'ENVIRONMENT': env_from_os},
                'timestamp': int(__import__('time').time() * 1000)
            }) + '\n')
        # #endregion
        self.stdout.write(f'\n1. Environment Variables:')
        self.stdout.write(f'   ENVIRONMENT (os.environ): {env_from_os}')
        
        # Check settings
        frontend_domain = getattr(settings, 'FRONTEND_DOMAIN', 'NOT SET')
        base_domain = getattr(settings, 'BASE_DOMAIN', 'NOT SET')
        debug = getattr(settings, 'DEBUG', 'NOT SET')
        # #region agent log
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({
                'sessionId': 'debug-session',
                'runId': 'run1',
                'hypothesisId': 'B',
                'location': 'debug_domain_issue.py:settings_check',
                'message': 'Settings values',
                'data': {
                    'FRONTEND_DOMAIN': frontend_domain,
                    'BASE_DOMAIN': base_domain,
                    'DEBUG': debug
                },
                'timestamp': int(__import__('time').time() * 1000)
            }) + '\n')
        # #endregion
        self.stdout.write(f'   FRONTEND_DOMAIN (settings): {frontend_domain}')
        self.stdout.write(f'   BASE_DOMAIN (settings): {base_domain}')
        self.stdout.write(f'   DEBUG (settings): {debug}')
        
        # Check database domains
        self.stdout.write(f'\n2. Database Domains (Public Schema):')
        with schema_context(get_public_schema_name()):
            all_domains = Domain.objects.all().select_related('tenant')
            # #region agent log
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({
                    'sessionId': 'debug-session',
                    'runId': 'run1',
                    'hypothesisId': 'C',
                    'location': 'debug_domain_issue.py:domain_check',
                    'message': 'All domains in database',
                    'data': {
                        'domains': [{'id': d.id, 'domain': d.domain, 'tenant': d.tenant.arabic_name, 'is_primary': d.is_primary} for d in all_domains]
                    },
                    'timestamp': int(__import__('time').time() * 1000)
                }) + '\n')
            # #endregion
            for domain in all_domains:
                self.stdout.write(f'   - Domain: {domain.domain}')
                self.stdout.write(f'     Tenant: {domain.tenant.arabic_name}')
                self.stdout.write(f'     Schema: {domain.tenant.schema_name}')
                self.stdout.write(f'     Subdomain: {domain.tenant.subdomain}')
                self.stdout.write(f'     Is Primary: {domain.is_primary}')
                self.stdout.write('')
            
            # Check public tenant specifically
            try:
                public_tenant = Tenant.objects.get(subdomain='public')
                # #region agent log
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({
                        'sessionId': 'debug-session',
                        'runId': 'run1',
                        'hypothesisId': 'D',
                        'location': 'debug_domain_issue.py:public_tenant_check',
                        'message': 'Public tenant found',
                        'data': {
                            'id': public_tenant.id,
                            'schema_name': public_tenant.schema_name,
                            'subdomain': public_tenant.subdomain,
                            'arabic_name': public_tenant.arabic_name
                        },
                        'timestamp': int(__import__('time').time() * 1000)
                    }) + '\n')
                # #endregion
                public_domains = Domain.objects.filter(tenant=public_tenant)
                # #region agent log
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({
                        'sessionId': 'debug-session',
                        'runId': 'run1',
                        'hypothesisId': 'D',
                        'location': 'debug_domain_issue.py:public_domains',
                        'message': 'Public tenant domains',
                        'data': {
                            'domains': [d.domain for d in public_domains],
                            'expected_dev': 'public.localhost',
                            'expected_prod': 'public.almohasseb.com'
                        },
                        'timestamp': int(__import__('time').time() * 1000)
                    }) + '\n')
                # #endregion
                self.stdout.write(f'\n3. Public Tenant Domains:')
                for domain in public_domains:
                    self.stdout.write(f'   - {domain.domain} (primary: {domain.is_primary})')
            except Tenant.DoesNotExist:
                # #region agent log
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({
                        'sessionId': 'debug-session',
                        'runId': 'run1',
                        'hypothesisId': 'D',
                        'location': 'debug_domain_issue.py:public_tenant_not_found',
                        'message': 'Public tenant not found',
                        'data': {},
                        'timestamp': int(__import__('time').time() * 1000)
                    }) + '\n')
                # #endregion
                self.stdout.write('\n3. Public Tenant: NOT FOUND')
        
        # Expected vs actual
        self.stdout.write(f'\n4. Expected vs Actual:')
        expected_dev = 'public.localhost'
        expected_prod = 'public.almohasseb.com'
        # #region agent log
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({
                'sessionId': 'debug-session',
                'runId': 'run1',
                'hypothesisId': 'E',
                'location': 'debug_domain_issue.py:expected_check',
                'message': 'Expected domain comparison',
                'data': {
                    'expected_dev': expected_dev,
                    'expected_prod': expected_prod,
                    'env': env_from_os,
                    'frontend_domain': frontend_domain
                },
                'timestamp': int(__import__('time').time() * 1000)
            }) + '\n')
        # #endregion
        self.stdout.write(f'   Expected (dev): {expected_dev}')
        self.stdout.write(f'   Expected (prod): {expected_prod}')
        self.stdout.write(f'   Current ENVIRONMENT: {env_from_os}')
        self.stdout.write(f'   Current FRONTEND_DOMAIN: {frontend_domain}')
        
        self.stdout.write('\n' + '=' * 60)

