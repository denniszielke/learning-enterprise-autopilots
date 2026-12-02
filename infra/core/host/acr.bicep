@description('Globally unique registry name: 5-50 letters and digits.')
@minLength(5)
@maxLength(50)
param name string
param location string
param tags object = {}
@allowed([
  'Basic'
  'Standard'
  'Premium'
])
param skuName string = 'Basic'

resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' = {
  name: name
  location: location
  tags: tags
  sku: {
    name: skuName
  }
  properties: {
    adminUserEnabled: false
    anonymousPullEnabled: false
    publicNetworkAccess: 'Enabled'
    roleAssignmentMode: 'LegacyRegistryPermissions'
  }
}

output id string = registry.id
output name string = registry.name
output loginServer string = registry.properties.loginServer
