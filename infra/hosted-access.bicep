targetScope = 'resourceGroup'

@description('Service-returned AgentIdentity.principal_id, NEVER client_id.')
@minLength(36)
@maxLength(36)
param hostedRuntimePrincipalId string
param accountName string
param projectName string
param searchServiceName string
param continuationIndexName string
@description('Composed read-source index names; separate from continuation writes.')
param readIndexNames array = []
param insightsName string
@description('Dedicated existing RBAC vault administered outside this application. No secret values.')
param authVaultName string
param deploymentSetupPrincipalId string = ''
@allowed(['User', 'Group', 'ServicePrincipal'])
param deploymentSetupPrincipalType string = 'User'

module foundry 'core/security/project-memory-access.bicep' = {
  name: 'hosted-foundry-user'
  params: {
    accountName: accountName
    projectName: projectName
    principalId: hostedRuntimePrincipalId
    principalType: 'ServicePrincipal'
  }
}
module continuation 'continuation-access.bicep' = {
  name: 'hosted-search-continuation'
  params: {
    searchServiceName: searchServiceName
    continuationIndexName: continuationIndexName
    continuationPrincipalId: hostedRuntimePrincipalId
    continuationPrincipalType: 'ServicePrincipal'
  }
}
module readIndexes 'core/security/search-index-data-access.json' = [for index in readIndexNames: {
  name: 'hosted-read-${uniqueString(index)}'
  params: {
    searchServiceName: searchServiceName
    indexName: index
    principalId: hostedRuntimePrincipalId
    principalType: 'ServicePrincipal'
    roleName: 'Search Index Data Reader'
  }
}]
module telemetry 'core/security/telemetry-ingestion-access.bicep' = {
  name: 'hosted-telemetry-ingestion'
  params: {
    insightsName: insightsName
    principalId: hostedRuntimePrincipalId
  }
}
module secret 'core/security/selected-secret-access.bicep' = {
  name: 'hosted-selected-auth-secret'
  params: {
    vaultName: authVaultName
    principalId: hostedRuntimePrincipalId
  }
}
module setupVaultReader 'core/security/selected-secret-access.bicep' = if (!empty(deploymentSetupPrincipalId)) {
  name: 'setup-vault-role-readback'
  params: {
    vaultName: authVaultName
    principalId: deploymentSetupPrincipalId
    principalType: deploymentSetupPrincipalType
    roleName: 'Reader'
  }
}
