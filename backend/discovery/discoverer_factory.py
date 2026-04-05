def get_discoverer(account):
    """Return the appropriate discoverer for the account's cloud provider."""
    if account.cloud_provider == 'AWS':
        from discovery.aws_discoverer import AWSResourceDiscoverer
        return AWSResourceDiscoverer(account)
    elif account.cloud_provider == 'AZURE':
        from discovery.azure_discoverer import AzureResourceDiscoverer
        return AzureResourceDiscoverer(account)
    raise ValueError(f'Unknown cloud provider: {account.cloud_provider}')
