param registryName string
@minLength(1)
param principalId string
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param principalType string
@allowed([
  'AcrPull'
  'AcrPush'
])
param roleName string

resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' existing = {
  name: registryName
}

var registryRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roleName == 'AcrPull'
  ? '7f951dda-4ed3-4680-a7ca-43fe172d538d'
  : '8311e382-0749-4cb8-b61a-304f252e45ec')

resource assignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: registry
  name: guid(registry.id, principalId, registryRoleId)
  properties: {
    roleDefinitionId: registryRoleId
    principalId: principalId
    principalType: principalType
    description: roleName == 'AcrPull' ? 'Pull agent images; no image publishing' : 'Publish locally built agent images; no registry administration'
  }
}
