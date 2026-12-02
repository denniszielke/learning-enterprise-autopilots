param searchServiceName string
param projectPrincipalId string

resource search 'Microsoft.Search/searchServices@2025-05-01' existing = {
  name: searchServiceName
}

var searchReaderRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '1407120a-92aa-4202-b7e9-c0e197c71c8f')
resource assignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, projectPrincipalId, searchReaderRoleId)
  properties: {
    roleDefinitionId: searchReaderRoleId
    principalId: projectPrincipalId
    principalType: 'ServicePrincipal'
    description: 'Read shared knowledge through the project connection; no index or content writes'
  }
}
