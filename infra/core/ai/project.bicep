param accountName string
param name string
param location string
param tags object = {}

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: accountName
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: account
  name: name
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    displayName: name
    description: 'Program Coordination Autopilot'
  }
}

output id string = project.id
output name string = project.name
output principalId string = project.identity.principalId
output endpoint string = 'https://${accountName}.services.ai.azure.com/api/projects/${project.name}'
