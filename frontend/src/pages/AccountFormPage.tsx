import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import TopNavbar from '../components/TopNavbar';
import { useAccount, useAccounts, useCreateAccount, useUpdateAccount } from '../api/accounts';

const CLOUD_PROVIDERS = [
  { value: 'AWS', label: 'Amazon Web Services (AWS)' },
  { value: 'AZURE', label: 'Microsoft Azure' },
];

const ACCOUNT_TYPES = [
  { value: 'MANAGEMENT', label: 'Management Account' },
  { value: 'MEMBER', label: 'Member Account' },
];

const ENVIRONMENTS = [
  { value: 'PRODUCTION', label: 'Production' },
  { value: 'STAGING', label: 'Staging' },
  { value: 'DEVELOPMENT', label: 'Development' },
  { value: 'SHARED', label: 'Shared Services' },
];

const DATA_CLASSIFICATIONS = [
  { value: 'CONFIDENTIAL', label: 'Confidential' },
  { value: 'RESTRICTED_EXTERNAL', label: 'Restricted External' },
  { value: 'INTERNAL', label: 'Internal' },
  { value: 'PUBLIC', label: 'Public' },
];

const AWS_REGION_GROUPS = [
  {
    label: 'North America',
    accent: 'region-group-na',
    regions: ['us-east-1', 'us-east-2', 'us-west-1', 'us-west-2', 'ca-central-1'],
  },
  {
    label: 'South America',
    accent: 'region-group-sa',
    regions: ['sa-east-1'],
  },
  {
    label: 'Europe',
    accent: 'region-group-eu',
    regions: ['eu-central-1', 'eu-west-1', 'eu-west-2', 'eu-west-3', 'eu-north-1'],
  },
  {
    label: 'Africa & Middle East',
    accent: 'region-group-af',
    regions: ['af-south-1', 'me-south-1'],
  },
  {
    label: 'Asia Pacific',
    accent: 'region-group-ap',
    regions: ['ap-south-1', 'ap-southeast-1', 'ap-southeast-2', 'ap-northeast-1', 'ap-northeast-2', 'ap-east-1'],
  },
];

const AZURE_REGION_GROUPS = [
  {
    label: 'Americas',
    accent: 'region-group-na',
    regions: ['eastus', 'eastus2', 'westus', 'westus2', 'westus3', 'centralus', 'northcentralus', 'southcentralus', 'canadacentral', 'canadaeast', 'brazilsouth'],
  },
  {
    label: 'Europe',
    accent: 'region-group-eu',
    regions: ['northeurope', 'westeurope', 'uksouth', 'ukwest', 'francecentral', 'germanywestcentral', 'norwayeast', 'swedencentral', 'switzerlandnorth'],
  },
  {
    label: 'Asia Pacific',
    accent: 'region-group-ap',
    regions: ['eastasia', 'southeastasia', 'japaneast', 'japanwest', 'australiaeast', 'australiasoutheast', 'centralindia', 'koreacentral'],
  },
  {
    label: 'Middle East & Africa',
    accent: 'region-group-af',
    regions: ['uaenorth', 'southafricanorth', 'qatarcentral'],
  },
];

export default function AccountFormPage() {
  const { id } = useParams<{ id: string }>();
  const isEdit = !!id;
  const navigate = useNavigate();

  const { data: existing, isLoading: loadingExisting } = useAccount(id || '');
  const { data: allAccounts } = useAccounts();
  const createAccount = useCreateAccount();
  const updateAccount = useUpdateAccount(id || '');

  const managementAccounts = allAccounts?.results.filter(
    (a) => a.account_type === 'MANAGEMENT' && a.id !== id
  ) || [];

  const [form, setForm] = useState({
    cloud_provider: 'AWS' as 'AWS' | 'AZURE',
    account_identifier: '',
    account_name: '',
    account_type: 'MEMBER',
    environment: 'DEVELOPMENT',
    default_data_classification: 'INTERNAL',
    is_active: true,
    credentials: {} as Record<string, string>,
    management_account: '' as string | null,
    discovery_regions: [] as string[],
  });
  const [errors, setErrors] = useState<Record<string, string[]>>({});

  useEffect(() => {
    if (existing && isEdit) {
      setForm({
        cloud_provider: existing.cloud_provider || 'AWS',
        account_identifier: existing.account_identifier,
        account_name: existing.account_name,
        account_type: existing.account_type,
        environment: existing.environment,
        default_data_classification: existing.default_data_classification || 'INTERNAL',
        is_active: existing.is_active,
        credentials: existing.credentials || {},
        management_account: existing.management_account || '',
        discovery_regions: existing.discovery_regions || [],
      });
    }
  }, [existing, isEdit]);

  function set(field: string, value: unknown) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  function setCredential(key: string, value: string) {
    setForm((prev) => ({
      ...prev,
      credentials: { ...prev.credentials, [key]: value },
    }));
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrors({});

    const payload: Record<string, unknown> = { ...form };
    // Send null instead of empty string for FK
    if (!payload.management_account) {
      payload.management_account = null;
    }
    // Clean up empty credential values
    const creds = { ...(payload.credentials as Record<string, string>) };
    for (const key of Object.keys(creds)) {
      if (!creds[key]) delete creds[key];
    }
    payload.credentials = Object.keys(creds).length > 0 ? creds : {};

    const mutation = isEdit ? updateAccount : createAccount;
    mutation.mutate(payload, {
      onSuccess: () => navigate('/accounts'),
      onError: (err: unknown) => {
        const axiosErr = err as { response?: { data?: Record<string, string[]> } };
        if (axiosErr.response?.data) {
          setErrors(axiosErr.response.data);
        }
      },
    });
  }

  if (isEdit && loadingExisting) {
    return (
      <>
        <TopNavbar breadcrumbs={[{ label: 'Cloud Accounts', href: '/accounts' }, { label: 'Loading...' }]} />
        <div className="text-center py-5">
          <div className="spinner-border" role="status" />
        </div>
      </>
    );
  }

  const title = isEdit ? `Edit ${existing?.account_name || ''}` : 'Add Account';
  const isPending = createAccount.isPending || updateAccount.isPending;
  const isManagement = form.account_type === 'MANAGEMENT';
  const isAWS = form.cloud_provider === 'AWS';
  const isAzure = form.cloud_provider === 'AZURE';
  const regionGroups = isAzure ? AZURE_REGION_GROUPS : AWS_REGION_GROUPS;

  return (
    <>
      <TopNavbar
        breadcrumbs={[
          { label: 'Cloud Accounts', href: '/accounts' },
          { label: title },
        ]}
      />

      <div className="row mt-1">
        <div className="col-lg-6">
          <div className="card">
            <div className="card-header"><strong>{title}</strong></div>
            <div className="card-body">
              <form onSubmit={handleSubmit}>
                {/* Provider Selection */}
                <div className="form-section">
                  <div className="form-section-title">Cloud Provider</div>
                  <div className="mb-3">
                    <label className="form-label">Provider *</label>
                    <select
                      className="form-select"
                      value={form.cloud_provider}
                      onChange={(e) => {
                        set('cloud_provider', e.target.value);
                        set('discovery_regions', []);
                        set('credentials', {});
                      }}
                      disabled={isEdit}
                    >
                      {CLOUD_PROVIDERS.map((o) => (
                        <option key={o.value} value={o.value}>{o.label}</option>
                      ))}
                    </select>
                    {isEdit && <div className="form-text">Provider cannot be changed after creation.</div>}
                  </div>
                </div>

                {/* Account Info */}
                <div className="form-section">
                  <div className="form-section-title">Account Info</div>
                  <div className="mb-3">
                    <label className="form-label">{isAWS ? 'Account ID' : 'Subscription ID'} *</label>
                    <input
                      type="text"
                      className={`form-control${errors.account_identifier ? ' is-invalid' : ''}`}
                      value={form.account_identifier}
                      onChange={(e) => set('account_identifier', e.target.value)}
                      placeholder={isAWS ? '123456789012' : 'xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx'}
                      maxLength={isAWS ? 12 : 36}
                      required
                    />
                    {errors.account_identifier && <div className="invalid-feedback">{errors.account_identifier.join(', ')}</div>}
                    <div className="form-text">{isAWS ? '12-digit AWS account ID' : 'Azure subscription ID (UUID)'}</div>
                  </div>

                  <div className="mb-3">
                    <label className="form-label">Account Name *</label>
                    <input
                      type="text"
                      className={`form-control${errors.account_name ? ' is-invalid' : ''}`}
                      value={form.account_name}
                      onChange={(e) => set('account_name', e.target.value)}
                      placeholder={isAWS ? 'my-aws-account' : 'my-azure-subscription'}
                      required
                    />
                    {errors.account_name && <div className="invalid-feedback">{errors.account_name.join(', ')}</div>}
                  </div>

                  <div className="row mb-3">
                    <div className="col-md-6">
                      <label className="form-label">Account Type</label>
                      <select className="form-select" value={form.account_type} onChange={(e) => set('account_type', e.target.value)}>
                        {ACCOUNT_TYPES.map((o) => (
                          <option key={o.value} value={o.value}>{o.label}</option>
                        ))}
                      </select>
                    </div>
                    <div className="col-md-6">
                      <label className="form-label">Environment</label>
                      <select className="form-select" value={form.environment} onChange={(e) => set('environment', e.target.value)}>
                        {ENVIRONMENTS.map((o) => (
                          <option key={o.value} value={o.value}>{o.label}</option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="row mb-3">
                    <div className="col-md-6">
                      <label className="form-label">Default Data Classification</label>
                      <select
                        className="form-select"
                        value={form.default_data_classification}
                        onChange={(e) => set('default_data_classification', e.target.value)}
                      >
                        {DATA_CLASSIFICATIONS.map((o) => (
                          <option key={o.value} value={o.value}>{o.label}</option>
                        ))}
                      </select>
                      <div className="form-text">Applied to newly-discovered assets on first sight. Existing assets keep their current value.</div>
                    </div>
                  </div>
                </div>

                {/* Discovery Regions */}
                <div className="form-section">
                  <div className="form-section-title">Discovery Regions</div>
                  {regionGroups.map((group) => (
                    <div key={group.label} className={`region-group ${group.accent} mb-3`}>
                      <div className="small fw-semibold mb-1" style={{ color: 'var(--color-text-secondary)' }}>{group.label}</div>
                      <div className="row row-cols-2 row-cols-md-3 g-1">
                        {group.regions.map((region) => (
                          <div className="col" key={region}>
                            <div className="form-check">
                              <input
                                type="checkbox"
                                className="form-check-input"
                                id={`region-${region}`}
                                checked={form.discovery_regions.includes(region)}
                                onChange={(e) => {
                                  const next = e.target.checked
                                    ? [...form.discovery_regions, region]
                                    : form.discovery_regions.filter((r) => r !== region);
                                  set('discovery_regions', next);
                                }}
                              />
                              <label className="form-check-label" htmlFor={`region-${region}`}>
                                {region}
                              </label>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                  <div className="form-text">
                    {form.discovery_regions.length === 0
                      ? 'No regions selected \u2014 uses global default regions.'
                      : `${form.discovery_regions.length} region(s) selected.`}
                  </div>
                </div>

                {/* Credentials */}
                {isAWS && isManagement && (
                  <div className="form-section">
                    <div className="form-section-title">AWS Credentials</div>
                    <div className="mb-3">
                      <label className="form-label">AWS Access Key ID</label>
                      <input
                        type="text"
                        className={`form-control${errors.credentials ? ' is-invalid' : ''}`}
                        value={form.credentials.aws_access_key_id || ''}
                        onChange={(e) => setCredential('aws_access_key_id', e.target.value)}
                        placeholder="AKIA..."
                      />
                      <div className="form-text">Leave blank to use the host machine's default credentials</div>
                    </div>

                    <div className="mb-3">
                      <label className="form-label">AWS Secret Access Key</label>
                      <input
                        type="password"
                        className="form-control"
                        value={form.credentials.aws_secret_access_key || ''}
                        onChange={(e) => setCredential('aws_secret_access_key', e.target.value)}
                        placeholder={isEdit ? '(unchanged)' : ''}
                      />
                      {isEdit && <div className="form-text">Leave blank to keep the existing secret key</div>}
                    </div>
                  </div>
                )}

                {isAzure && (
                  <div className="form-section">
                    <div className="form-section-title">Azure Credentials</div>
                    <div className="mb-3">
                      <label className="form-label">Tenant ID *</label>
                      <input
                        type="text"
                        className={`form-control${errors.credentials ? ' is-invalid' : ''}`}
                        value={form.credentials.tenant_id || ''}
                        onChange={(e) => setCredential('tenant_id', e.target.value)}
                        placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                      />
                    </div>

                    <div className="mb-3">
                      <label className="form-label">Client ID *</label>
                      <input
                        type="text"
                        className="form-control"
                        value={form.credentials.client_id || ''}
                        onChange={(e) => setCredential('client_id', e.target.value)}
                        placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                      />
                    </div>

                    <div className="mb-3">
                      <label className="form-label">Client Secret *</label>
                      <input
                        type="password"
                        className="form-control"
                        value={form.credentials.client_secret || ''}
                        onChange={(e) => setCredential('client_secret', e.target.value)}
                        placeholder={isEdit ? '(unchanged)' : ''}
                      />
                      {isEdit && <div className="form-text">Leave blank to keep the existing secret</div>}
                    </div>

                    <div className="mb-3">
                      <label className="form-label">Subscription ID</label>
                      <input
                        type="text"
                        className="form-control"
                        value={form.credentials.subscription_id || ''}
                        onChange={(e) => setCredential('subscription_id', e.target.value)}
                        placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                      />
                      <div className="form-text">If different from the Account ID above</div>
                    </div>
                  </div>
                )}

                {isAWS && !isManagement && (
                  <div className="form-section">
                    <div className="form-section-title">Organization</div>
                    <div className="mb-3">
                      <label className="form-label">Management Account</label>
                      <select
                        className={`form-select${errors.management_account ? ' is-invalid' : ''}`}
                        value={form.management_account || ''}
                        onChange={(e) => set('management_account', e.target.value || null)}
                      >
                        <option value="">{'\u2014'} None (use default credentials) {'\u2014'}</option>
                        {managementAccounts.map((a) => (
                          <option key={a.id} value={a.id}>{a.account_name} ({a.account_identifier})</option>
                        ))}
                      </select>
                      {errors.management_account && <div className="invalid-feedback">{errors.management_account.join(', ')}</div>}
                    </div>

                    <div className="mb-3">
                      <label className="form-label">Organization Role Name</label>
                      <input
                        type="text"
                        className="form-control"
                        value={form.credentials.organization_role_name || ''}
                        onChange={(e) => setCredential('organization_role_name', e.target.value)}
                        placeholder="OrganizationAccountAccessRole"
                      />
                    </div>
                  </div>
                )}

                {/* Settings */}
                <div className="form-section">
                  <div className="form-section-title">Settings</div>
                  <div className="mb-3 form-check">
                    <input
                      type="checkbox"
                      className="form-check-input"
                      id="is_active"
                      checked={form.is_active}
                      onChange={(e) => set('is_active', e.target.checked)}
                    />
                    <label className="form-check-label" htmlFor="is_active">Active</label>
                  </div>
                </div>

                <div className="d-flex gap-2">
                  <button type="submit" className="btn btn-primary" disabled={isPending}>
                    {isPending ? 'Saving...' : 'Save'}
                  </button>
                  <button type="button" className="btn btn-outline-secondary" onClick={() => navigate('/accounts')}>
                    Cancel
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
