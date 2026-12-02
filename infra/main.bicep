targetScope = 'resourceGroup'

import { KnowledgeSearchConfig } from 'core/search/knowledge-config.bicep'

@description('Public Azure region supporting Memory Preview AND both selected model/SKU versions.')
@minLength(1)
param location string

@description('Globally unique lowercase letters/digits/hyphens; also the Entra custom subdomain.')
@minLength(2)
@maxLength(64)
param accountName string

@description('Use only letters, digits, underscore and hyphen to match the runtime endpoint contract.')
@minLength(2)
@maxLength(64)
param projectName string = 'program-coordinator'

@minLength(2)
@maxLength(60)
param searchServiceName string

@description('Globally unique registry name: 5-50 letters and digits, no hyphens.')
@minLength(5)
@maxLength(50)
param containerRegistryName string = 'acrautopilot${uniqueString(resourceGroup().id, accountName)}'
@allowed([
  'Basic'
  'Standard'
  'Premium'
])
param containerRegistrySku string = 'Basic'
@description('Optional image publisher Entra OBJECT ID. Empty means no image publishing grant.')
param registryPublisherPrincipalId string = ''
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param registryPublisherPrincipalType string = 'User'
@description('Separate explicit ACR Tasks builder OBJECT ID; grants privileged task execution, not runtime.')
param registryBuildPrincipalId string = ''
@allowed(['User', 'Group', 'ServicePrincipal'])
param registryBuildPrincipalType string = 'User'

type ModelConfig = {
  name: string
  version: string
  sku: 'Standard' | 'GlobalStandard' | 'DataZoneStandard'
  @minValue(1)
  capacity: int
}

@description('Explicit compatible Azure OpenAI chat model/version/SKU/quota; no automatic selection.')
param chatModel ModelConfig
@description('Explicit compatible Azure OpenAI embedding model/version/SKU/quota.')
param embeddingModel ModelConfig

@allowed([
  'basic'
  'standard'
])
param searchSku string = 'basic'
@description('Opt-in graph-compatible Search; explicit paid plan consent. Does not grant private preview or create graph data.')
param knowledgeSearch KnowledgeSearchConfig = { mode: 'disabled' }
@description('Optional knowledge definition setup OBJECT ID; separate from runtime and continuation.')
param knowledgeSetupPrincipalId string = ''
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param knowledgeSetupPrincipalType string = 'User'
@minLength(1)
@maxLength(128)
param memoryStoreName string = 'program-coordinator-private'
@description('Optional trusted local operator Entra OBJECT ID, not application/client ID. Empty means no local grant.')
param localPrincipalId string = ''
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param localPrincipalType string = 'User'
@description('Opt-in setup operator OBJECT ID for Python connection/Memory setup, never runtime.')
param deploymentSetupPrincipalId string = ''
@allowed(['User', 'Group', 'ServicePrincipal'])
param deploymentSetupPrincipalType string = 'User'
@description('Discovered hosted runtime OBJECT ID. Empty: no hosted grants. Never use the local UAMI clientId.')
param hostedRuntimePrincipalId string = ''
@description('Dedicated externally administered RBAC vault; required only with a hosted principal.')
param hostedAuthVaultName string = ''
@description('JSON array emitted by project composition/hosted identity binding; default no remote read grants.')
param readIndexNamesJson string = '[]'
param continuationIndexName string = 'autopilot-continuations'
@description('Optional trusted Search continuation caller OBJECT ID; independent of Memory access.')
param continuationPrincipalId string = ''
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param continuationPrincipalType string = 'User'
@description('Optional trusted Search index setup OBJECT ID; never automatically assigned to runtime.')
param continuationSetupPrincipalId string = ''
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param continuationSetupPrincipalType string = 'User'
param tags object = {}

var suffix = uniqueString(resourceGroup().id, accountName, projectName)
var readIndexNames = array(json(readIndexNamesJson))

module account 'core/ai/account.bicep' = {
  name: 'foundry-account'
  params: {
    name: accountName
    location: location
    tags: tags
  }
}
module project 'core/ai/project.bicep' = {
  name: 'foundry-project'
  params: {
    accountName: account.outputs.name
    name: projectName
    location: location
    tags: tags
  }
}
module chat 'core/ai/model-deployment.bicep' = {
  name: 'memory-chat-deployment'
  params: {
    accountName: account.outputs.name
    deploymentName: 'memory-chat'
    modelName: chatModel.name
    modelVersion: chatModel.version
    skuName: chatModel.sku
    capacity: chatModel.capacity
  }
}
module embedding 'core/ai/model-deployment.bicep' = {
  name: 'memory-embedding-deployment'
  params: {
    accountName: account.outputs.name
    deploymentName: 'memory-embedding'
    modelName: embeddingModel.name
    modelVersion: embeddingModel.version
    skuName: embeddingModel.sku
    capacity: embeddingModel.capacity
  }
  dependsOn: [
    chat
  ]
}
module identity 'core/host/identity.bicep' = {
  name: 'runtime-identity'
  params: {
    name: 'id-autopilot-${suffix}'
    location: location
    tags: tags
  }
}
module registry 'core/host/acr.bicep' = {
  name: 'container-registry'
  params: {
    name: containerRegistryName
    location: location
    tags: tags
    skuName: containerRegistrySku
  }
}
module projectRegistryPullAccess 'core/security/registry-image-access.bicep' = {
  name: 'project-registry-pull-access'
  params: {
    registryName: registry.outputs.name
    principalId: project.outputs.principalId
    principalType: 'ServicePrincipal'
    roleName: 'AcrPull'
  }
}
module registryPublisherAccess 'core/security/registry-image-access.bicep' = if (!empty(registryPublisherPrincipalId)) {
  name: 'registry-publisher-access'
  params: {
    registryName: registry.outputs.name
    principalId: registryPublisherPrincipalId
    principalType: registryPublisherPrincipalType
    roleName: 'AcrPush'
  }
}
module registryBuildAccess 'core/security/registry-build-access.bicep' = if (!empty(registryBuildPrincipalId)) {
  name: 'registry-quick-build-access'
  params: {
    registryName: registry.outputs.name
    principalId: registryBuildPrincipalId
    principalType: registryBuildPrincipalType
  }
}
module projectModelAccess 'core/security/account-memory-access.bicep' = {
  name: 'project-memory-model-access'
  params: {
    accountName: account.outputs.name
    projectPrincipalId: project.outputs.principalId
  }
}
module runtimeMemoryAccess 'core/security/project-memory-access.bicep' = {
  name: 'runtime-memory-access'
  params: {
    accountName: account.outputs.name
    projectName: project.outputs.name
    principalId: identity.outputs.principalId
    principalType: 'ServicePrincipal'
  }
}
module localMemoryAccess 'core/security/project-memory-access.bicep' = if (!empty(localPrincipalId)) {
  name: 'local-memory-access'
  params: {
    accountName: account.outputs.name
    projectName: project.outputs.name
    principalId: localPrincipalId
    principalType: localPrincipalType
  }
}
module deploymentSetupAccess 'core/security/project-setup-access.bicep' = if (!empty(deploymentSetupPrincipalId)) {
  name: 'deployment-project-setup-access'
  params: {
    accountName: account.outputs.name
    projectName: project.outputs.name
    principalId: deploymentSetupPrincipalId
    principalType: deploymentSetupPrincipalType
  }
}
module deploymentMemoryAccess 'core/security/project-memory-access.bicep' = if (!empty(deploymentSetupPrincipalId)) {
  name: 'deployment-memory-setup-access'
  params: {
    accountName: account.outputs.name
    projectName: project.outputs.name
    principalId: deploymentSetupPrincipalId
    principalType: deploymentSetupPrincipalType
  }
}
module search 'core/search/service.bicep' = if (knowledgeSearch.mode == 'disabled') {
  name: 'shared-knowledge-search'
  params: {
    name: searchServiceName
    location: location
    tags: tags
    skuName: searchSku
  }
}
module graphSearch 'core/search/graph-service.bicep' = if (knowledgeSearch.mode == 'native') {
  name: 'native-knowledge-search'
  params: {
    name: searchServiceName
    tags: tags
    config: knowledgeSearch
  }
}

var searchId = knowledgeSearch.mode == 'native' ? graphSearch!.outputs.id : search!.outputs.id
var searchEndpoint = knowledgeSearch.mode == 'native' ? graphSearch!.outputs.endpoint : search!.outputs.endpoint

module searchModelAccess 'core/security/search-model-access.bicep' = if (knowledgeSearch.mode == 'native' ? knowledgeSearch.modelAccess : false) {
  name: 'knowledge-search-model-access'
  params: {
    accountName: account.outputs.name
    principalId: graphSearch!.outputs.principalId
  }
}
module knowledgeSetupAccess 'core/security/search-object-access.bicep' = if (knowledgeSearch.mode == 'native' && !empty(knowledgeSetupPrincipalId)) {
  name: 'knowledge-definition-setup-access'
  params: {
    searchServiceName: searchServiceName
    principalId: knowledgeSetupPrincipalId
    principalType: knowledgeSetupPrincipalType
    roleName: 'Search Service Contributor'
  }
  dependsOn: [
    search
    graphSearch
  ]
}
module searchReaderAccess 'core/security/search-reader-access.bicep' = {
  name: 'project-search-read-access'
  params: {
    searchServiceName: searchServiceName
    projectPrincipalId: project.outputs.principalId
  }
  dependsOn: [
    search
    graphSearch
  ]
}
module workspace 'core/monitor/loganalytics.bicep' = {
  name: 'log-analytics'
  params: {
    name: 'log-autopilot-${suffix}'
    location: location
    tags: tags
  }
}
module continuationAccess 'continuation-access.bicep' = {
  name: 'continuation-access'
  params: {
    searchServiceName: searchServiceName
    continuationIndexName: continuationIndexName
    continuationPrincipalId: continuationPrincipalId
    continuationPrincipalType: continuationPrincipalType
    continuationSetupPrincipalId: continuationSetupPrincipalId
    continuationSetupPrincipalType: continuationSetupPrincipalType
  }
  dependsOn: [
    search
    graphSearch
  ]
}
module runtimeContinuationAccess 'continuation-access.bicep' = {
  name: 'runtime-continuation-access'
  params: {
    searchServiceName: searchServiceName
    continuationIndexName: continuationIndexName
    continuationPrincipalId: identity.outputs.principalId
    continuationPrincipalType: 'ServicePrincipal'
  }
  dependsOn: [
    search
    graphSearch
  ]
}
module localReadIndexes 'core/security/search-index-data-access.json' = [for index in readIndexNames: if (!empty(localPrincipalId)) {
  name: 'local-read-${uniqueString(index)}'
  params: {
    searchServiceName: searchServiceName
    indexName: index
    principalId: localPrincipalId
    principalType: localPrincipalType
    roleName: 'Search Index Data Reader'
  }
  dependsOn: [
    search
    graphSearch
  ]
}]
module localReadSchema 'core/security/search-object-access.bicep' = if (!empty(localPrincipalId) && !empty(readIndexNames)) {
  name: 'local-read-schema'
  params: {
    searchServiceName: searchServiceName
    principalId: localPrincipalId
    principalType: localPrincipalType
    roleName: 'Reader'
  }
  dependsOn: [
    search
    graphSearch
  ]
}
module insights 'core/monitor/applicationinsights.bicep' = {
  name: 'application-insights'
  params: {
    name: 'appi-autopilot-${suffix}'
    location: location
    tags: tags
    workspaceId: workspace.outputs.id
  }
}
module runtimeTelemetryAccess 'core/security/telemetry-ingestion-access.bicep' = {
  name: 'runtime-telemetry-ingestion'
  params: {
    insightsName: 'appi-autopilot-${suffix}'
    principalId: identity.outputs.principalId
  }
  dependsOn: [
    insights
  ]
}
module setupMonitoringReadAccess 'core/security/telemetry-ingestion-access.bicep' = if (!empty(deploymentSetupPrincipalId)) {
  name: 'setup-monitoring-configuration-read'
  params: {
    insightsName: 'appi-autopilot-${suffix}'
    principalId: deploymentSetupPrincipalId
    principalType: deploymentSetupPrincipalType
    roleName: 'Reader'
  }
  dependsOn: [
    insights
  ]
}
module hostedAccess 'hosted-access.bicep' = if (!empty(hostedRuntimePrincipalId)) {
  name: 'actual-hosted-runtime-access'
  params: {
    hostedRuntimePrincipalId: hostedRuntimePrincipalId
    readIndexNames: readIndexNames
    accountName: account.outputs.name
    projectName: project.outputs.name
    searchServiceName: searchServiceName
    continuationIndexName: continuationIndexName
    insightsName: 'appi-autopilot-${suffix}'
    authVaultName: hostedAuthVaultName
    deploymentSetupPrincipalId: deploymentSetupPrincipalId
    deploymentSetupPrincipalType: deploymentSetupPrincipalType
  }
  dependsOn: [
    search
    graphSearch
    insights
  ]
}

output FOUNDRY_PROJECT_ENDPOINT string = project.outputs.endpoint
@description('Intended data-plane name only. ARM does NOT create this store.')
output FOUNDRY_MEMORY_STORE_NAME string = memoryStoreName
output MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME string = chat.outputs.name
output MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME string = embedding.outputs.name
output AZURE_AI_SEARCH_ENDPOINT string = searchEndpoint
output KNOWLEDGE_SEARCH_MODE string = knowledgeSearch.mode
output KNOWLEDGE_SEARCH_SKU string = knowledgeSearch.mode == 'native' ? knowledgeSearch.sku : searchSku
output KNOWLEDGE_SEARCH_LOCATION string = knowledgeSearch.mode == 'native' ? knowledgeSearch.location : location
output KNOWLEDGE_RETRIEVAL_PLAN string = knowledgeSearch.mode == 'native' ? knowledgeSearch.knowledgeRetrieval : ''
output KNOWLEDGE_SEARCH_ARM_API_VERSION string = knowledgeSearch.mode == 'native' ? '2026-09-01-preview' : '2025-05-01'
output KNOWLEDGE_SEARCH_DATA_API_VERSION string = knowledgeSearch.mode == 'native' ? '2026-11-01-preview' : ''
output AUTOPILOT_STATE_INDEX string = continuationAccess.outputs.AUTOPILOT_STATE_INDEX
output AUTOPILOT_READ_INDEX_NAMES_JSON string = string(readIndexNames)
output HOSTED_RUNTIME_PRINCIPAL_ID string = hostedRuntimePrincipalId
output HOSTED_AUTH_VAULT_NAME string = hostedAuthVaultName
@description('Intended Python-managed connection, not created by Bicep.')
output AZURE_AI_SEARCH_CONNECTION_NAME string = 'shared-knowledge-search'
output AZURE_AI_SEARCH_CONNECTION_ID string = '${project.outputs.id}/connections/shared-knowledge-search'
output AZURE_CONTAINER_REGISTRY_NAME string = registry.outputs.name
output AZURE_CONTAINER_REGISTRY_ENDPOINT string = registry.outputs.loginServer
output AZURE_CONTAINER_REGISTRY_RESOURCE_ID string = registry.outputs.id
@description('Intended Python-managed connection, not created by Bicep.')
output AZURE_CONTAINER_REGISTRY_CONNECTION_NAME string = 'acr-connection'
output AZURE_CONTAINER_REGISTRY_CONNECTION_ID string = '${project.outputs.id}/connections/acr-connection'
output AZURE_CLIENT_ID string = identity.outputs.clientId
output runtimeIdentityResourceId string = identity.outputs.id
output runtimeIdentityPrincipalId string = identity.outputs.principalId
output foundryAccountId string = account.outputs.id
output foundryProjectId string = project.outputs.id
output searchServiceId string = searchId
output applicationInsightsResourceId string = insights.outputs.id
output logAnalyticsWorkspaceId string = workspace.outputs.id
