targetScope = 'resourceGroup'

@description('Existing Search service in this resource group; no service/index is created here.')
@minLength(2)
@maxLength(60)
param searchServiceName string
@minLength(2)
@maxLength(128)
param continuationIndexName string = 'autopilot-continuations'
@description('Trusted runtime Entra OBJECT ID. Empty creates no runtime grants.')
param continuationPrincipalId string = ''
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param continuationPrincipalType string = 'User'
@description('Trusted setup Entra OBJECT ID. Empty creates no index-management grant.')
param continuationSetupPrincipalId string = ''
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param continuationSetupPrincipalType string = 'User'

// JSON supports Search's documented index RBAC scope without a fictitious ARM index.
module content 'core/security/search-index-data-access.json' = if (!empty(continuationPrincipalId)) {
  name: 'continuation-content-access'
  params: {
    searchServiceName: searchServiceName
    indexName: continuationIndexName
    principalId: continuationPrincipalId
    principalType: continuationPrincipalType
  }
}
module schema 'core/security/search-object-access.bicep' = if (!empty(continuationPrincipalId)) {
  name: 'continuation-schema-read-access'
  params: {
    searchServiceName: searchServiceName
    principalId: continuationPrincipalId
    principalType: continuationPrincipalType
    roleName: 'Reader'
  }
}
module setup 'core/security/search-object-access.bicep' = if (!empty(continuationSetupPrincipalId)) {
  name: 'continuation-index-setup-access'
  params: {
    searchServiceName: searchServiceName
    principalId: continuationSetupPrincipalId
    principalType: continuationSetupPrincipalType
    roleName: 'Search Service Contributor'
  }
}

@description('Intent only; Python data-plane readback must confirm the index exists.')
output AUTOPILOT_STATE_INDEX string = continuationIndexName
