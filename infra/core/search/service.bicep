param name string
param location string
param tags object = {}
@allowed([
  'basic'
  'standard'
])
param skuName string = 'basic'

resource service 'Microsoft.Search/searchServices@2025-05-01' = {
  name: name
  location: location
  tags: tags
  sku: {
    name: skuName
  }
  properties: {
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
    replicaCount: 1
    partitionCount: 1
    hostingMode: 'Default'
    semanticSearch: 'disabled'
  }
}

output id string = service.id
output name string = service.name
output endpoint string = 'https://${service.name}.search.windows.net'
