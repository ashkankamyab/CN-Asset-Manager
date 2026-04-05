import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import boto3
from botocore.config import Config
from django.conf import settings

from accounts.models import CloudAccount
from discovery.base_discoverer import BaseResourceDiscoverer

logger = logging.getLogger(__name__)

BOTO_CONFIG = Config(
    retries={'max_attempts': 3, 'mode': 'adaptive'},
    connect_timeout=10,
    read_timeout=30,
)


class AWSResourceDiscoverer(BaseResourceDiscoverer):
    def __init__(self, account, root_session=None):
        super().__init__(account)
        self.root_session = root_session or self._build_management_session()
        self.session = self._get_session_for_account()

    def _build_management_session(self):
        if self.account.account_type == CloudAccount.AccountType.MANAGEMENT:
            mgmt = self.account
        else:
            mgmt = self.account.management_account

        if mgmt:
            key = mgmt.get_credential('aws_access_key_id')
            secret = mgmt.get_credential('aws_secret_access_key')
            if key and secret:
                return boto3.Session(aws_access_key_id=key, aws_secret_access_key=secret)
        return boto3.Session()

    def _get_session_for_account(self):
        if self.account.account_type == CloudAccount.AccountType.MANAGEMENT:
            return self.root_session
        sts = self.root_session.client('sts', config=BOTO_CONFIG)
        role_name = self.account.get_credential(
            'organization_role_name', 'OrganizationAccountAccessRole'
        )
        role_arn = f"arn:aws:iam::{self.account.account_identifier}:role/{role_name}"
        try:
            response = sts.assume_role(
                RoleArn=role_arn,
                RoleSessionName='AssetDiscovery',
                DurationSeconds=3600,
            )
            creds = response['Credentials']
            return boto3.Session(
                aws_access_key_id=creds['AccessKeyId'],
                aws_secret_access_key=creds['SecretAccessKey'],
                aws_session_token=creds['SessionToken'],
            )
        except Exception as e:
            logger.error(f"Failed to assume role for account {self.account.account_identifier}: {e}")
            raise

    def test_connection(self):
        if self.account.account_type == CloudAccount.AccountType.MEMBER:
            # Session creation already tests assume_role
            pass
        sts = self.session.client('sts', config=Config(connect_timeout=5, read_timeout=10))
        sts.get_caller_identity()
        return True

    def discover_all_regions(self):
        account_regions = getattr(self.account, 'discovery_regions', None)
        if account_regions:
            return list(account_regions)
        configured = getattr(settings, 'DISCOVERY_REGIONS', [])
        if configured:
            return list(configured)
        try:
            ec2 = self.session.client('ec2', region_name=settings.AWS_DEFAULT_REGION, config=BOTO_CONFIG)
            response = ec2.describe_regions(AllRegions=False)
            return [r['RegionName'] for r in response['Regions']]
        except Exception as e:
            logger.error(f"Failed to list regions: {e}")
            return [settings.AWS_DEFAULT_REGION]

    def discover_all_resources(self):
        all_resources = []
        for method in [self.discover_s3_buckets, self.discover_cloudfront_distributions, self.discover_route53_hosted_zones]:
            try:
                all_resources.extend(method(self.session))
            except Exception as e:
                self.errors.append(f"{method.__name__}: {e}")
                logger.error(f"Error in {method.__name__}: {e}")

        regions = self.discover_all_regions()
        max_workers = getattr(settings, 'DISCOVERY_CONCURRENT_REGIONS', 5)

        def discover_region(region):
            region_resources = []
            regional_methods = [
                self.discover_ec2_instances,
                self.discover_vpcs,
                self.discover_eks_clusters,
                self.discover_rds_clusters,
                self.discover_rds_instances,
                self.discover_elasticache_clusters,
                self.discover_load_balancers,
                self.discover_lambda_functions,
                self.discover_ecr_repositories,
                self.discover_cognito_user_pools,
                self.discover_opensearch_domains,
                self.discover_msk_clusters,
            ]
            for method in regional_methods:
                try:
                    region_resources.extend(method(self.session, region))
                except Exception as e:
                    self.errors.append(f"{method.__name__} in {region}: {e}")
                    logger.debug(f"Error in {method.__name__} for {region}: {e}")
            return region_resources

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(discover_region, region): region for region in regions}
            for future in as_completed(futures):
                region = futures[future]
                try:
                    all_resources.extend(future.result())
                except Exception as e:
                    self.errors.append(f"Region {region}: {e}")
                    logger.error(f"Error discovering region {region}: {e}")

        return all_resources

    def _normalize_tags(self, tags_list):
        if not tags_list:
            return {}
        if isinstance(tags_list, dict):
            return tags_list
        return {t.get('Key', ''): t.get('Value', '') for t in tags_list if isinstance(t, dict)}

    def _get_name_from_tags(self, tags_list, fallback=''):
        tags = self._normalize_tags(tags_list)
        return tags.get('Name', fallback)

    def _resource(self, name, service_type, resource_id, identifier, region, status='ACTIVE', **extra):
        """Helper to build a standardized resource dict."""
        d = {
            'name': name,
            'service_type': service_type,
            'cloud_resource_id': resource_id,
            'cloud_resource_identifier': identifier,
            'cloud_region': region,
            'asset_type': 'AWS_SERVICE',
            'status': status,
            'tags': {},
            'metadata': {},
        }
        d.update(extra)
        return d

    def discover_ec2_instances(self, session, region):
        resources = []
        ec2 = session.client('ec2', region_name=region, config=BOTO_CONFIG)
        paginator = ec2.get_paginator('describe_instances')
        for page in paginator.paginate():
            for reservation in page['Reservations']:
                for instance in reservation['Instances']:
                    tags = self._normalize_tags(instance.get('Tags', []))
                    name = tags.get('Name', instance['InstanceId'])
                    ips, dns = [], []
                    if instance.get('PublicIpAddress'):
                        ips.append(instance['PublicIpAddress'])
                    if instance.get('PrivateIpAddress'):
                        ips.append(instance['PrivateIpAddress'])
                    if instance.get('PublicDnsName'):
                        dns.append(instance['PublicDnsName'])
                    if instance.get('PrivateDnsName'):
                        dns.append(instance['PrivateDnsName'])
                    state = instance.get('State', {}).get('Name', 'unknown')
                    status = 'ACTIVE' if state == 'running' else 'INACTIVE' if state == 'stopped' else 'UNKNOWN'
                    resources.append(self._resource(
                        name, 'EC2', instance['InstanceId'],
                        f"arn:aws:ec2:{region}:{self.account.account_identifier}:instance/{instance['InstanceId']}",
                        region, status,
                        ip_addresses=ips, dns_names=dns, tags=tags,
                        metadata={
                            'instance_type': instance.get('InstanceType'),
                            'state': state,
                            'launch_time': str(instance.get('LaunchTime', '')),
                            'vpc_id': instance.get('VpcId'),
                            'subnet_id': instance.get('SubnetId'),
                            'ami_id': instance.get('ImageId'),
                            'platform': instance.get('Platform', 'linux'),
                            'architecture': instance.get('Architecture'),
                            'key_name': instance.get('KeyName'),
                        },
                    ))
        return resources

    def discover_vpcs(self, session, region):
        resources = []
        ec2 = session.client('ec2', region_name=region, config=BOTO_CONFIG)
        for vpc in ec2.describe_vpcs()['Vpcs']:
            tags = self._normalize_tags(vpc.get('Tags', []))
            resources.append(self._resource(
                tags.get('Name', vpc['VpcId']), 'VPC', vpc['VpcId'],
                f"arn:aws:ec2:{region}:{self.account.account_identifier}:vpc/{vpc['VpcId']}",
                region, 'ACTIVE' if vpc.get('State') == 'available' else 'UNKNOWN',
                tags=tags, metadata={
                    'cidr_block': vpc.get('CidrBlock'),
                    'is_default': vpc.get('IsDefault', False),
                    'dhcp_options_id': vpc.get('DhcpOptionsId'),
                    'instance_tenancy': vpc.get('InstanceTenancy'),
                },
            ))
        return resources

    def discover_eks_clusters(self, session, region):
        resources = []
        eks = session.client('eks', region_name=region, config=BOTO_CONFIG)
        try:
            cluster_names = eks.list_clusters()['clusters']
        except Exception:
            return resources
        for cluster_name in cluster_names:
            try:
                cluster = eks.describe_cluster(name=cluster_name)['cluster']
                tags = cluster.get('tags', {})
                resources.append(self._resource(
                    cluster_name, 'EKS', cluster_name, cluster.get('arn', ''), region,
                    'ACTIVE' if cluster.get('status') == 'ACTIVE' else 'UNKNOWN',
                    tags=tags,
                    dns_names=[cluster.get('endpoint', '')] if cluster.get('endpoint') else [],
                    metadata={
                        'version': cluster.get('version'),
                        'platform_version': cluster.get('platformVersion'),
                        'endpoint': cluster.get('endpoint'),
                        'role_arn': cluster.get('roleArn'),
                        'vpc_id': cluster.get('resourcesVpcConfig', {}).get('vpcId'),
                        'created_at': str(cluster.get('createdAt', '')),
                    },
                ))
            except Exception as e:
                logger.debug(f"Error describing EKS cluster {cluster_name}: {e}")
        return resources

    def discover_rds_clusters(self, session, region):
        resources = []
        rds = session.client('rds', region_name=region, config=BOTO_CONFIG)
        try:
            for page in rds.get_paginator('describe_db_clusters').paginate():
                for cluster in page['DBClusters']:
                    tags = self._normalize_tags(cluster.get('TagList', []))
                    dns = []
                    if cluster.get('Endpoint'):
                        dns.append(cluster['Endpoint'])
                    if cluster.get('ReaderEndpoint'):
                        dns.append(cluster['ReaderEndpoint'])
                    resources.append(self._resource(
                        cluster['DBClusterIdentifier'], 'RDS',
                        cluster['DBClusterIdentifier'], cluster.get('DBClusterArn', ''),
                        region, 'ACTIVE' if cluster.get('Status') == 'available' else 'UNKNOWN',
                        dns_names=dns, tags=tags, metadata={
                            'engine': cluster.get('Engine'),
                            'engine_version': cluster.get('EngineVersion'),
                            'storage_encrypted': cluster.get('StorageEncrypted'),
                            'multi_az': cluster.get('MultiAZ'),
                            'cluster_members': [m.get('DBInstanceIdentifier') for m in cluster.get('DBClusterMembers', [])],
                            'created_at': str(cluster.get('ClusterCreateTime', '')),
                        },
                    ))
        except Exception as e:
            logger.debug(f"Error discovering RDS clusters in {region}: {e}")
        return resources

    def discover_rds_instances(self, session, region):
        resources = []
        rds = session.client('rds', region_name=region, config=BOTO_CONFIG)
        try:
            for page in rds.get_paginator('describe_db_instances').paginate():
                for db in page['DBInstances']:
                    if db.get('DBClusterIdentifier'):
                        continue
                    tags = self._normalize_tags(db.get('TagList', []))
                    dns = []
                    if db.get('Endpoint', {}).get('Address'):
                        dns.append(db['Endpoint']['Address'])
                    resources.append(self._resource(
                        db['DBInstanceIdentifier'], 'RDS',
                        db['DBInstanceIdentifier'], db.get('DBInstanceArn', ''),
                        region, 'ACTIVE' if db.get('DBInstanceStatus') == 'available' else 'UNKNOWN',
                        dns_names=dns, tags=tags, metadata={
                            'engine': db.get('Engine'),
                            'engine_version': db.get('EngineVersion'),
                            'instance_class': db.get('DBInstanceClass'),
                            'storage_type': db.get('StorageType'),
                            'allocated_storage': db.get('AllocatedStorage'),
                            'multi_az': db.get('MultiAZ'),
                            'storage_encrypted': db.get('StorageEncrypted'),
                            'created_at': str(db.get('InstanceCreateTime', '')),
                        },
                    ))
        except Exception as e:
            logger.debug(f"Error discovering RDS instances in {region}: {e}")
        return resources

    def discover_elasticache_clusters(self, session, region):
        resources = []
        ec = session.client('elasticache', region_name=region, config=BOTO_CONFIG)
        try:
            for page in ec.get_paginator('describe_cache_clusters').paginate(ShowCacheNodeInfo=True):
                for cluster in page['CacheClusters']:
                    dns = []
                    if cluster.get('ConfigurationEndpoint', {}).get('Address'):
                        dns.append(cluster['ConfigurationEndpoint']['Address'])
                    for node in cluster.get('CacheNodes', []):
                        if node.get('Endpoint', {}).get('Address'):
                            dns.append(node['Endpoint']['Address'])
                    resources.append(self._resource(
                        cluster['CacheClusterId'], 'ELASTICACHE',
                        cluster['CacheClusterId'], cluster.get('ARN', ''),
                        region, 'ACTIVE' if cluster.get('CacheClusterStatus') == 'available' else 'UNKNOWN',
                        dns_names=dns, metadata={
                            'engine': cluster.get('Engine'),
                            'engine_version': cluster.get('EngineVersion'),
                            'cache_node_type': cluster.get('CacheNodeType'),
                            'num_cache_nodes': cluster.get('NumCacheNodes'),
                            'created_at': str(cluster.get('CacheClusterCreateTime', '')),
                        },
                    ))
        except Exception as e:
            logger.debug(f"Error discovering ElastiCache in {region}: {e}")
        return resources

    def discover_load_balancers(self, session, region):
        resources = []
        elbv2 = session.client('elbv2', region_name=region, config=BOTO_CONFIG)
        try:
            for page in elbv2.get_paginator('describe_load_balancers').paginate():
                for lb in page['LoadBalancers']:
                    lb_type = lb.get('Type', 'application')
                    service_type = 'ALB' if lb_type == 'application' else 'NLB'
                    dns = [lb['DNSName']] if lb.get('DNSName') else []
                    tags = {}
                    try:
                        tag_resp = elbv2.describe_tags(ResourceArns=[lb['LoadBalancerArn']])
                        for desc in tag_resp.get('TagDescriptions', []):
                            tags = self._normalize_tags(desc.get('Tags', []))
                    except Exception:
                        pass
                    resources.append(self._resource(
                        lb['LoadBalancerName'], service_type,
                        lb['LoadBalancerName'], lb.get('LoadBalancerArn', ''),
                        region, 'ACTIVE' if lb.get('State', {}).get('Code') == 'active' else 'UNKNOWN',
                        dns_names=dns, tags=tags, metadata={
                            'type': lb_type,
                            'scheme': lb.get('Scheme'),
                            'vpc_id': lb.get('VpcId'),
                            'availability_zones': [az.get('ZoneName') for az in lb.get('AvailabilityZones', [])],
                            'created_at': str(lb.get('CreatedTime', '')),
                        },
                    ))
        except Exception as e:
            logger.debug(f"Error discovering load balancers in {region}: {e}")
        return resources

    def discover_lambda_functions(self, session, region):
        resources = []
        lam = session.client('lambda', region_name=region, config=BOTO_CONFIG)
        try:
            for page in lam.get_paginator('list_functions').paginate():
                for fn in page['Functions']:
                    tags = fn.get('Tags', {}) or {}
                    resources.append(self._resource(
                        fn['FunctionName'], 'LAMBDA',
                        fn['FunctionName'], fn.get('FunctionArn', ''),
                        region, 'ACTIVE',
                        tags=tags if isinstance(tags, dict) else {}, metadata={
                            'runtime': fn.get('Runtime'),
                            'handler': fn.get('Handler'),
                            'memory_size': fn.get('MemorySize'),
                            'timeout': fn.get('Timeout'),
                            'last_modified': fn.get('LastModified'),
                            'code_size': fn.get('CodeSize'),
                            'description': fn.get('Description'),
                        },
                    ))
        except Exception as e:
            logger.debug(f"Error discovering Lambda functions in {region}: {e}")
        return resources

    def discover_ecr_repositories(self, session, region):
        resources = []
        ecr = session.client('ecr', region_name=region, config=BOTO_CONFIG)
        try:
            for page in ecr.get_paginator('describe_repositories').paginate():
                for repo in page['repositories']:
                    name = repo['repositoryName']
                    arn = repo.get('repositoryArn', '')
                    uri = repo.get('repositoryUri', '')
                    tags = {}
                    try:
                        tags = self._normalize_tags(ecr.list_tags_for_resource(resourceArn=arn).get('tags', []))
                    except Exception:
                        pass
                    resources.append(self._resource(
                        name, 'ECR', name, arn, region, 'ACTIVE',
                        url=f'https://{uri}' if uri else '',
                        dns_names=[uri] if uri else [], tags=tags,
                        metadata={'repository_uri': uri, 'created_at': str(repo.get('createdAt', ''))},
                    ))
        except Exception as e:
            logger.debug(f"Error discovering ECR in {region}: {e}")
        return resources

    def discover_cognito_user_pools(self, session, region):
        resources = []
        cognito = session.client('cognito-idp', region_name=region, config=BOTO_CONFIG)
        try:
            pools, kwargs = [], {'MaxResults': 60}
            while True:
                response = cognito.list_user_pools(**kwargs)
                pools.extend(response.get('UserPools', []))
                if 'NextToken' not in response:
                    break
                kwargs['NextToken'] = response['NextToken']
            for pool in pools:
                pool_id = pool['Id']
                try:
                    detail = cognito.describe_user_pool(UserPoolId=pool_id)['UserPool']
                    resources.append(self._resource(
                        pool['Name'], 'COGNITO', pool_id, detail.get('Arn', ''),
                        region, 'ACTIVE',
                        tags=detail.get('UserPoolTags', {}), metadata={
                            'estimated_users': detail.get('EstimatedNumberOfUsers'),
                            'mfa_configuration': detail.get('MfaConfiguration'),
                            'created_at': str(detail.get('CreationDate', '')),
                            'last_modified': str(detail.get('LastModifiedDate', '')),
                        },
                    ))
                except Exception as e:
                    logger.debug(f"Error describing Cognito pool {pool_id}: {e}")
        except Exception as e:
            logger.debug(f"Error discovering Cognito in {region}: {e}")
        return resources

    def discover_opensearch_domains(self, session, region):
        resources = []
        opensearch = session.client('opensearch', region_name=region, config=BOTO_CONFIG)
        try:
            for dn in opensearch.list_domain_names().get('DomainNames', []):
                domain_name = dn['DomainName']
                try:
                    domain = opensearch.describe_domain(DomainName=domain_name)['DomainStatus']
                    dns = []
                    if domain.get('Endpoint'):
                        dns.append(domain['Endpoint'])
                    if domain.get('Endpoints'):
                        dns.extend(domain['Endpoints'].values())
                    tags = {}
                    if domain.get('ARN'):
                        try:
                            tags = self._normalize_tags(opensearch.list_tags(ARN=domain['ARN']).get('TagList', []))
                        except Exception:
                            pass
                    resources.append(self._resource(
                        domain_name, 'OPENSEARCH', domain_name, domain.get('ARN', ''),
                        region, 'ACTIVE' if not domain.get('Deleted', False) else 'INACTIVE',
                        dns_names=dns, tags=tags, metadata={
                            'engine_version': domain.get('EngineVersion'),
                            'instance_type': domain.get('ClusterConfig', {}).get('InstanceType'),
                            'instance_count': domain.get('ClusterConfig', {}).get('InstanceCount'),
                            'ebs_enabled': domain.get('EBSOptions', {}).get('EBSEnabled'),
                            'encryption_at_rest': domain.get('EncryptionAtRestOptions', {}).get('Enabled'),
                            'created': domain.get('Created'),
                        },
                    ))
                except Exception as e:
                    logger.debug(f"Error describing OpenSearch domain {domain_name}: {e}")
        except Exception as e:
            logger.debug(f"Error discovering OpenSearch in {region}: {e}")
        return resources

    def discover_msk_clusters(self, session, region):
        resources = []
        kafka = session.client('kafka', region_name=region, config=BOTO_CONFIG)
        try:
            for page in kafka.get_paginator('list_clusters_v2').paginate():
                for cluster in page.get('ClusterInfoList', []):
                    name = cluster.get('ClusterName', '')
                    provisioned = cluster.get('Provisioned', {})
                    metadata = {
                        'cluster_type': cluster.get('ClusterType'),
                        'state': cluster.get('State'),
                        'created_at': str(cluster.get('CreationTime', '')),
                    }
                    if provisioned:
                        metadata.update({
                            'kafka_version': provisioned.get('CurrentBrokerSoftwareInfo', {}).get('KafkaVersion'),
                            'broker_type': provisioned.get('BrokerNodeGroupInfo', {}).get('InstanceType'),
                            'number_of_broker_nodes': provisioned.get('NumberOfBrokerNodes'),
                            'enhanced_monitoring': provisioned.get('EnhancedMonitoring'),
                            'storage_mode': provisioned.get('StorageMode'),
                        })
                    state = cluster.get('State', '')
                    status = 'ACTIVE' if state == 'ACTIVE' else 'INACTIVE' if state == 'DELETING' else 'UNKNOWN'
                    resources.append(self._resource(
                        name, 'MSK', name, cluster.get('ClusterArn', ''),
                        region, status,
                        tags=cluster.get('Tags', {}) or {}, metadata=metadata,
                    ))
        except Exception as e:
            logger.debug(f"Error discovering MSK in {region}: {e}")
        return resources

    def discover_s3_buckets(self, session):
        resources = []
        s3 = session.client('s3', region_name=settings.AWS_DEFAULT_REGION, config=BOTO_CONFIG)
        try:
            for bucket in s3.list_buckets().get('Buckets', []):
                bucket_name = bucket.get('Name') or bucket.get('BucketName')
                region = settings.AWS_DEFAULT_REGION
                try:
                    region = s3.get_bucket_location(Bucket=bucket_name).get('LocationConstraint') or 'us-east-1'
                except Exception:
                    pass
                tags = {}
                try:
                    tags = self._normalize_tags(s3.get_bucket_tagging(Bucket=bucket_name).get('TagSet', []))
                except Exception:
                    pass
                resources.append(self._resource(
                    bucket_name, 'S3', bucket_name, f"arn:aws:s3:::{bucket_name}",
                    region, 'ACTIVE',
                    url=f's3://{bucket_name}',
                    dns_names=[f'{bucket_name}.s3.{region}.amazonaws.com'],
                    tags=tags, metadata={'created_at': str(bucket.get('CreationDate', ''))},
                ))
        except Exception as e:
            logger.debug(f"Error discovering S3 buckets: {e}")
        return resources

    def discover_cloudfront_distributions(self, session):
        resources = []
        cf = session.client('cloudfront', region_name='us-east-1', config=BOTO_CONFIG)
        try:
            for page in cf.get_paginator('list_distributions').paginate():
                for dist in page.get('DistributionList', {}).get('Items', []):
                    dns = [dist['DomainName']] if dist.get('DomainName') else []
                    if dist.get('Aliases', {}).get('Items'):
                        dns.extend(dist['Aliases']['Items'])
                    tags = {}
                    try:
                        tags = self._normalize_tags(
                            cf.list_tags_for_resource(Resource=dist['ARN']).get('Tags', {}).get('Items', [])
                        )
                    except Exception:
                        pass
                    resources.append(self._resource(
                        dist.get('Comment', dist['Id']) or dist['Id'], 'CLOUDFRONT',
                        dist['Id'], dist.get('ARN', ''), 'global',
                        'ACTIVE' if dist.get('Enabled') else 'INACTIVE',
                        dns_names=dns, tags=tags, metadata={
                            'status': dist.get('Status'),
                            'price_class': dist.get('PriceClass'),
                            'http_version': dist.get('HttpVersion'),
                            'is_ipv6_enabled': dist.get('IsIPV6Enabled'),
                            'web_acl_id': dist.get('WebACLId'),
                        },
                    ))
        except Exception as e:
            logger.debug(f"Error discovering CloudFront: {e}")
        return resources

    def discover_route53_hosted_zones(self, session):
        resources = []
        r53 = session.client('route53', region_name='us-east-1', config=BOTO_CONFIG)
        try:
            for page in r53.get_paginator('list_hosted_zones').paginate():
                for zone in page['HostedZones']:
                    zone_id = zone['Id'].split('/')[-1]
                    tags = {}
                    try:
                        tags = self._normalize_tags(
                            r53.list_tags_for_resource(ResourceType='hostedzone', ResourceId=zone_id)
                            .get('ResourceTagSet', {}).get('Tags', [])
                        )
                    except Exception:
                        pass
                    resources.append(self._resource(
                        zone['Name'].rstrip('.'), 'ROUTE53', zone_id,
                        f"arn:aws:route53:::hostedzone/{zone_id}", 'global', 'ACTIVE',
                        tags=tags, metadata={
                            'record_count': zone.get('ResourceRecordSetCount'),
                            'is_private': zone.get('Config', {}).get('PrivateZone', False),
                            'comment': zone.get('Config', {}).get('Comment', ''),
                        },
                    ))
        except Exception as e:
            logger.debug(f"Error discovering Route53: {e}")
        return resources
