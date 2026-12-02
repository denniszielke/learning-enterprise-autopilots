param registryName string
@minLength(1)
param principalId string
@allowed(['User', 'Group', 'ServicePrincipal'])
param principalType string = 'User'

resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' existing = {
  name: registryName
}
// Explicit publisher/build trust boundary; task directives can access registry
// data. Never assign this role to the application runtime or the project MI.
var roleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'fb382eab-e894-4461-af04-94435c366c3f')
resource assignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: registry
  name: guid(registry.id, principalId, roleId)
  properties: {
    principalId: principalId
    principalType: principalType
    roleDefinitionId: roleId
    description: 'Explicit ACR quick-build operator; includes privileged registry task execution'
  }
}
