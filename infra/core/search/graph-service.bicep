import { NativeSearchConfig } from 'knowledge-config.bicep'

param name string
param tags object = {}
param config NativeSearchConfig

resource service 'Microsoft.Search/searchServices@2026-09-01-preview' = {
  name: name
  location: config.location
  tags: tags
  sku: {
    name: config.sku
  }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
    semanticSearch: 'standard'
    knowledgeRetrieval: config.knowledgeRetrieval
  }
}

output id string = service.id
output name string = service.name
output endpoint string = 'https://${service.name}.search.windows.net'
output principalId string = service.identity.principalId
