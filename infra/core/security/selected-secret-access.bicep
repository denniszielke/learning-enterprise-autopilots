param vaultName string
@minLength(1)
param principalId string
@allowed(['User', 'Group', 'ServicePrincipal'])
param principalType string = 'ServicePrincipal'
@allowed(['Key Vault Secrets User', 'Reader'])
param roleName string = 'Key Vault Secrets User'

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: vaultName
}
var roleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roleName == 'Reader'
  ? 'acdd72a7-3385-48ef-bd42-f606fba81ae7'
  : '4633458b-17de-408a-b874-0445c86b69e6')
resource assignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: vault
  name: guid(vault.id, principalId, roleId)
  properties: {
    principalId: principalId
    principalType: principalType
    roleDefinitionId: roleId
    description: 'Hosted auth bootstrap; dedicated external RBAC vault, no list or bulk loading in application'
  }
}
