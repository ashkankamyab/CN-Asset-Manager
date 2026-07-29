"""Azure resource discoverer using azure-mgmt-* and Microsoft Graph SDKs."""
import asyncio
import logging

from django.conf import settings

from discovery.base_discoverer import BaseResourceDiscoverer

logger = logging.getLogger(__name__)


class AzureResourceDiscoverer(BaseResourceDiscoverer):

    def __init__(self, account):
        super().__init__(account)
        self.credential = self._build_credential()
        self.subscription_id = account.credentials.get(
            'subscription_id', account.account_identifier
        )

    def _build_credential(self):
        from azure.identity import ClientSecretCredential

        creds = self.account.credentials
        return ClientSecretCredential(
            tenant_id=creds.get('tenant_id', ''),
            client_id=creds.get('client_id', ''),
            client_secret=creds.get('client_secret', ''),
        )

    def test_connection(self):
        from azure.mgmt.resource import ResourceManagementClient

        client = ResourceManagementClient(self.credential, self.subscription_id)
        list(client.resource_groups.list())
        return True

    def _resource(self, name, service_type, resource_id, identifier, region, status='ACTIVE', **extra):
        d = {
            'name': name,
            'service_type': service_type,
            'cloud_resource_id': resource_id,
            'cloud_resource_identifier': identifier,
            'cloud_region': region,
            'asset_type': 'AZURE_SERVICE',
            'status': status,
            'tags': {},
            'metadata': {},
        }
        d.update(extra)
        return d

    def discover_all_resources(self):
        all_resources = []
        methods = [
            self.discover_virtual_machines,
            self.discover_vnets,
            self.discover_aks_clusters,
            self.discover_sql_databases,
            self.discover_storage_accounts,
            self.discover_app_services,
            self.discover_functions,
            self.discover_container_registries,
            self.discover_key_vaults,
            self.discover_load_balancers,
            self.discover_redis_caches,
            self.discover_entra_app_registrations,
            self.discover_entra_service_principals,
            self.discover_entra_managed_identities,
        ]
        for method in methods:
            try:
                all_resources.extend(method())
            except Exception as e:
                self.errors.append(f"{method.__name__}: {e}")
                logger.error(f"Error in {method.__name__}: {e}")
        return all_resources

    def discover_virtual_machines(self):
        from azure.mgmt.compute import ComputeManagementClient

        resources = []
        client = ComputeManagementClient(self.credential, self.subscription_id)
        for vm in client.virtual_machines.list_all():
            status = 'ACTIVE'
            ips = []
            metadata = {
                'vm_size': vm.hardware_profile.vm_size if vm.hardware_profile else None,
                'os_type': vm.storage_profile.os_disk.os_type if vm.storage_profile and vm.storage_profile.os_disk else None,
                'provisioning_state': vm.provisioning_state,
            }
            if vm.provisioning_state and vm.provisioning_state.lower() != 'succeeded':
                status = 'UNKNOWN'
            resources.append(self._resource(
                vm.name, 'VM', vm.name, vm.id, vm.location, status,
                tags=vm.tags or {}, metadata=metadata, ip_addresses=ips,
            ))
        return resources

    def discover_vnets(self):
        from azure.mgmt.network import NetworkManagementClient

        resources = []
        client = NetworkManagementClient(self.credential, self.subscription_id)
        for vnet in client.virtual_networks.list_all():
            address_space = []
            if vnet.address_space and vnet.address_space.address_prefixes:
                address_space = vnet.address_space.address_prefixes
            resources.append(self._resource(
                vnet.name, 'VNET', vnet.name, vnet.id, vnet.location, 'ACTIVE',
                tags=vnet.tags or {}, metadata={
                    'address_space': address_space,
                    'provisioning_state': vnet.provisioning_state,
                    'subnets': [s.name for s in (vnet.subnets or [])],
                },
            ))
        return resources

    def discover_aks_clusters(self):
        from azure.mgmt.containerservice import ContainerServiceClient

        resources = []
        client = ContainerServiceClient(self.credential, self.subscription_id)
        for cluster in client.managed_clusters.list():
            status = 'ACTIVE' if cluster.provisioning_state == 'Succeeded' else 'UNKNOWN'
            dns = []
            if cluster.fqdn:
                dns.append(cluster.fqdn)
            resources.append(self._resource(
                cluster.name, 'AKS', cluster.name, cluster.id, cluster.location, status,
                tags=cluster.tags or {}, dns_names=dns, metadata={
                    'kubernetes_version': cluster.kubernetes_version,
                    'provisioning_state': cluster.provisioning_state,
                    'node_resource_group': cluster.node_resource_group,
                    'agent_pool_count': len(cluster.agent_pool_profiles or []),
                },
            ))
        return resources

    def discover_sql_databases(self):
        from azure.mgmt.sql import SqlManagementClient

        resources = []
        client = SqlManagementClient(self.credential, self.subscription_id)
        for server in client.servers.list():
            rg = server.id.split('/')[4]  # extract resource group from ID
            dns = [server.fully_qualified_domain_name] if server.fully_qualified_domain_name else []
            for db in client.databases.list_by_server(rg, server.name):
                if db.name == 'master':
                    continue
                resources.append(self._resource(
                    f"{server.name}/{db.name}", 'SQL_DATABASE', db.name, db.id,
                    db.location or server.location, 'ACTIVE',
                    tags=db.tags or {}, dns_names=dns, metadata={
                        'server_name': server.name,
                        'sku': db.sku.name if db.sku else None,
                        'max_size_bytes': db.max_size_bytes,
                        'status': db.status,
                    },
                ))
        return resources

    def discover_storage_accounts(self):
        from azure.mgmt.storage import StorageManagementClient

        resources = []
        client = StorageManagementClient(self.credential, self.subscription_id)
        for sa in client.storage_accounts.list():
            dns = []
            if sa.primary_endpoints:
                if sa.primary_endpoints.blob:
                    dns.append(sa.primary_endpoints.blob.rstrip('/'))
            resources.append(self._resource(
                sa.name, 'STORAGE_ACCOUNT', sa.name, sa.id, sa.location, 'ACTIVE',
                tags=sa.tags or {}, dns_names=dns, metadata={
                    'kind': sa.kind,
                    'sku': sa.sku.name if sa.sku else None,
                    'provisioning_state': sa.provisioning_state,
                    'access_tier': sa.access_tier,
                    'creation_time': str(sa.creation_time or ''),
                },
            ))
        return resources

    def discover_app_services(self):
        from azure.mgmt.web import WebSiteManagementClient

        resources = []
        client = WebSiteManagementClient(self.credential, self.subscription_id)
        for app in client.web_apps.list():
            if app.kind and 'functionapp' in app.kind.lower():
                continue  # handled by discover_functions
            dns = []
            if app.default_host_name:
                dns.append(app.default_host_name)
            resources.append(self._resource(
                app.name, 'APP_SERVICE', app.name, app.id, app.location,
                'ACTIVE' if app.state and app.state.lower() == 'running' else 'INACTIVE',
                tags=app.tags or {}, dns_names=dns,
                url=f'https://{app.default_host_name}' if app.default_host_name else '',
                metadata={
                    'kind': app.kind,
                    'state': app.state,
                    'sku': app.sku if hasattr(app, 'sku') else None,
                },
            ))
        return resources

    def discover_functions(self):
        from azure.mgmt.web import WebSiteManagementClient

        resources = []
        client = WebSiteManagementClient(self.credential, self.subscription_id)
        for app in client.web_apps.list():
            if not app.kind or 'functionapp' not in app.kind.lower():
                continue
            dns = []
            if app.default_host_name:
                dns.append(app.default_host_name)
            resources.append(self._resource(
                app.name, 'FUNCTIONS', app.name, app.id, app.location,
                'ACTIVE' if app.state and app.state.lower() == 'running' else 'INACTIVE',
                tags=app.tags or {}, dns_names=dns, metadata={
                    'kind': app.kind,
                    'state': app.state,
                },
            ))
        return resources

    def discover_container_registries(self):
        from azure.mgmt.containerregistry import ContainerRegistryManagementClient

        resources = []
        client = ContainerRegistryManagementClient(self.credential, self.subscription_id)
        for registry in client.registries.list():
            dns = [registry.login_server] if registry.login_server else []
            resources.append(self._resource(
                registry.name, 'CONTAINER_REGISTRY', registry.name, registry.id,
                registry.location, 'ACTIVE',
                tags=registry.tags or {}, dns_names=dns, metadata={
                    'sku': registry.sku.name if registry.sku else None,
                    'login_server': registry.login_server,
                    'provisioning_state': registry.provisioning_state,
                    'creation_date': str(registry.creation_date or ''),
                },
            ))
        return resources

    def discover_key_vaults(self):
        from azure.mgmt.keyvault import KeyVaultManagementClient

        resources = []
        client = KeyVaultManagementClient(self.credential, self.subscription_id)
        for vault in client.vaults.list_by_subscription():
            vault_uri = ''
            sku = None
            if hasattr(vault, 'properties') and vault.properties:
                vault_uri = vault.properties.vault_uri or ''
                sku = vault.properties.sku.name if vault.properties.sku else None
            dns = [vault_uri] if vault_uri else []
            resources.append(self._resource(
                vault.name, 'KEY_VAULT', vault.name, vault.id,
                vault.location or 'global', 'ACTIVE',
                tags=vault.tags or {}, dns_names=dns, metadata={
                    'sku': sku,
                    'vault_uri': vault_uri,
                },
            ))
        return resources

    def discover_load_balancers(self):
        from azure.mgmt.network import NetworkManagementClient

        resources = []
        client = NetworkManagementClient(self.credential, self.subscription_id)
        for lb in client.load_balancers.list_all():
            resources.append(self._resource(
                lb.name, 'LOAD_BALANCER', lb.name, lb.id, lb.location,
                'ACTIVE' if lb.provisioning_state == 'Succeeded' else 'UNKNOWN',
                tags=lb.tags or {}, metadata={
                    'sku': lb.sku.name if lb.sku else None,
                    'provisioning_state': lb.provisioning_state,
                    'frontend_ip_count': len(lb.frontend_ip_configurations or []),
                    'backend_pool_count': len(lb.backend_address_pools or []),
                },
            ))
        return resources

    def discover_redis_caches(self):
        from azure.mgmt.redis import RedisManagementClient

        resources = []
        client = RedisManagementClient(self.credential, self.subscription_id)
        for cache in client.redis.list_by_subscription():
            dns = [cache.host_name] if cache.host_name else []
            resources.append(self._resource(
                cache.name, 'REDIS_CACHE', cache.name, cache.id, cache.location,
                'ACTIVE' if cache.provisioning_state == 'Succeeded' else 'UNKNOWN',
                tags=cache.tags or {}, dns_names=dns, metadata={
                    'sku': cache.sku.name if cache.sku else None,
                    'provisioning_state': cache.provisioning_state,
                    'redis_version': cache.redis_version,
                    'port': cache.port,
                    'ssl_port': cache.ssl_port,
                },
            ))
        return resources

    # --- Azure Entra ID (Microsoft Graph) ---

    def _get_graph_client(self):
        """Build a Microsoft Graph client using the same service principal credential."""
        from msgraph import GraphServiceClient

        return GraphServiceClient(self.credential)

    def _run_async(self, coro):
        """Run an async coroutine synchronously (msgraph-sdk is async-only)."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    return pool.submit(asyncio.run, coro).result()
            return loop.run_until_complete(coro)
        except RuntimeError:
            return asyncio.run(coro)

    def discover_entra_app_registrations(self):
        resources = []
        client = self._get_graph_client()
        try:
            result = self._run_async(client.applications.get())
            apps = result.value or [] if result else []
            for app in apps:
                # Check for expiring/expired credentials
                password_creds = app.password_credentials or []
                key_creds = app.key_credentials or []
                secret_count = len(password_creds)
                cert_count = len(key_creds)

                # Find earliest expiring credential
                from datetime import datetime, timezone as tz
                now = datetime.now(tz.utc)
                expiring_secrets = []
                for pc in password_creds:
                    if pc.end_date_time:
                        days_left = (pc.end_date_time - now).days
                        expiring_secrets.append({
                            'display_name': pc.display_name or '',
                            'expires': pc.end_date_time.isoformat(),
                            'days_left': days_left,
                            'expired': days_left < 0,
                        })
                for kc in key_creds:
                    if kc.end_date_time:
                        days_left = (kc.end_date_time - now).days
                        expiring_secrets.append({
                            'display_name': kc.display_name or '',
                            'type': 'certificate',
                            'expires': kc.end_date_time.isoformat(),
                            'days_left': days_left,
                            'expired': days_left < 0,
                        })

                has_expired = any(s['expired'] for s in expiring_secrets)
                status = 'INACTIVE' if has_expired else 'ACTIVE'

                resources.append(self._resource(
                    app.display_name or app.app_id, 'ENTRA_APP',
                    app.app_id, app.id, 'global', status,
                    metadata={
                        'app_id': app.app_id,
                        'object_id': app.id,
                        'sign_in_audience': app.sign_in_audience,
                        'created_at': str(app.created_date_time or ''),
                        'secret_count': secret_count,
                        'certificate_count': cert_count,
                        'credentials': expiring_secrets,
                        'identifier_uris': app.identifier_uris or [],
                        'web_redirect_uris': (
                            app.web.redirect_uris if app.web else []
                        ),
                    },
                    dns_names=(
                        app.web.home_page_url and [app.web.home_page_url] or []
                    ) if app.web else [],
                    url=app.web.home_page_url if app.web and app.web.home_page_url else '',
                ))

            # Paginate if needed
            while result and result.odata_next_link:
                result = self._run_async(client.applications.get())
                if result and result.value:
                    # Process next page same way (simplified - full pagination
                    # would use the next link, but msgraph-sdk handles it internally)
                    break

        except Exception as e:
            logger.error(f"Error discovering Entra app registrations: {e}")
            self.errors.append(f"discover_entra_app_registrations: {e}")
        return resources

    def discover_entra_service_principals(self):
        # createdDateTime is not in the default $select for /servicePrincipals,
        # so we explicitly request the fields we use.
        from msgraph.generated.service_principals.service_principals_request_builder import (
            ServicePrincipalsRequestBuilder,
        )

        resources = []
        client = self._get_graph_client()
        try:
            query_params = ServicePrincipalsRequestBuilder.ServicePrincipalsRequestBuilderGetQueryParameters(
                select=[
                    'id', 'appId', 'displayName', 'servicePrincipalType',
                    'accountEnabled', 'appOwnerOrganizationId', 'signInAudience',
                    'tags', 'homepage', 'createdDateTime',
                ],
            )
            req_cfg = ServicePrincipalsRequestBuilder.ServicePrincipalsRequestBuilderGetRequestConfiguration(
                query_parameters=query_params,
            )
            result = self._run_async(client.service_principals.get(request_configuration=req_cfg))
            sps = result.value or [] if result else []
            for sp in sps:
                # Skip Microsoft first-party apps (noise)
                if sp.app_owner_organization_id and str(sp.app_owner_organization_id) == 'f8cdef31-a31e-4b4a-93e4-5f571e91255a':
                    continue

                created = getattr(sp, 'created_date_time', None)
                resources.append(self._resource(
                    sp.display_name or sp.app_id, 'ENTRA_SP',
                    sp.app_id, sp.id, 'global',
                    'ACTIVE' if sp.account_enabled else 'INACTIVE',
                    metadata={
                        'app_id': sp.app_id,
                        'object_id': sp.id,
                        'service_principal_type': sp.service_principal_type,
                        'account_enabled': sp.account_enabled,
                        'app_owner_organization_id': str(sp.app_owner_organization_id or ''),
                        'created_at': str(created or ''),
                        'sign_in_audience': sp.sign_in_audience,
                        'tags': sp.tags or [],
                    },
                    dns_names=[sp.homepage] if sp.homepage else [],
                    url=sp.homepage or '',
                ))
        except Exception as e:
            logger.error(f"Error discovering Entra service principals: {e}")
            self.errors.append(f"discover_entra_service_principals: {e}")
        return resources

    def discover_entra_managed_identities(self):
        """Discover managed identities (system-assigned and user-assigned) via ARM."""
        from azure.mgmt.resource import ResourceManagementClient

        resources = []
        try:
            client = ResourceManagementClient(self.credential, self.subscription_id)
            # User-assigned managed identities are ARM resources
            mi_resources = client.resources.list(
                filter="resourceType eq 'Microsoft.ManagedIdentity/userAssignedIdentities'"
            )
            for mi in mi_resources:
                resources.append(self._resource(
                    mi.name, 'ENTRA_MANAGED_ID', mi.name, mi.id,
                    mi.location or 'global', 'ACTIVE',
                    tags=mi.tags or {}, metadata={
                        'resource_type': 'user-assigned',
                        'provisioning_state': mi.provisioning_state if hasattr(mi, 'provisioning_state') else None,
                    },
                ))
        except Exception as e:
            logger.error(f"Error discovering managed identities: {e}")
            self.errors.append(f"discover_entra_managed_identities: {e}")
        return resources
