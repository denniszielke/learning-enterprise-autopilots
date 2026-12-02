param accountName string
param projectPrincipalId string

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: accountName
}

// Memory Preview explicitly requires the project identity on its parent account.
var foundryUserRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '53ca6127-db72-4b80-b1b0-d745d6d5456d')
resource assignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: account
  name: guid(account.id, projectPrincipalId, foundryUserRoleId)
  properties: {
    roleDefinitionId: foundryUserRoleId
    principalId: projectPrincipalId
    principalType: 'ServicePrincipal'
    description: 'Foundry Memory Preview project identity prerequisite'
  }
}
