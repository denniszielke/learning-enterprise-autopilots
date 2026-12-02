param accountName string
param deploymentName string
@minLength(1)
param modelName string
@minLength(1)
param modelVersion string
@allowed([
  'Standard'
  'GlobalStandard'
  'DataZoneStandard'
])
param skuName string
@minValue(1)
param capacity int

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: accountName
}

resource deployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: account
  name: deploymentName
  sku: {
    name: skuName
    capacity: capacity
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: modelName
      version: modelVersion
    }
    versionUpgradeOption: 'NoAutoUpgrade'
  }
}

output name string = deployment.name
output id string = deployment.id
