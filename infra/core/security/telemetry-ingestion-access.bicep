param insightsName string
@minLength(1)
param principalId string
@allowed(['User', 'Group', 'ServicePrincipal'])
param principalType string = 'ServicePrincipal'
@allowed(['Monitoring Metrics Publisher', 'Reader'])
param roleName string = 'Monitoring Metrics Publisher'

resource insights 'Microsoft.Insights/components@2020-02-02' existing = {
  name: insightsName
}
// Ingestion only. Query/Log Analytics Reader/privileged data access not needed.
var roleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roleName == 'Reader'
  ? 'acdd72a7-3385-48ef-bd42-f606fba81ae7'
  : '3913510d-42f4-4e42-8a64-420c390055eb')
resource assignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: insights
  name: guid(insights.id, principalId, roleId)
  properties: {
    principalId: principalId
    principalType: principalType
    roleDefinitionId: roleId
    description: 'Identity-authenticated ingestion by the actual emitting runtime'
  }
}
