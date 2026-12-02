param searchServiceName string
@minLength(1)
param principalId string
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param principalType string
@allowed([
  'Reader'
  'Search Service Contributor'
])
param roleName string

resource search 'Microsoft.Search/searchServices@2025-05-01' existing = {
  name: searchServiceName
}

var roleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roleName == 'Reader'
  ? 'acdd72a7-3385-48ef-bd42-f606fba81ae7'
  : '7ca78c08-252a-4471-8644-bb5ff32d4ba0')

resource assignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, principalId, roleId)
  properties: {
    roleDefinitionId: roleId
    principalId: principalId
    principalType: principalType
    description: roleName == 'Reader'
      ? 'Read Search index definitions; no document access or index writes'
      : 'Trusted opt-in index setup operator; service object management, not runtime access'
  }
}
