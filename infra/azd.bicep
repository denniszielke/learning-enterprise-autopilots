targetScope = 'subscription'

import { KnowledgeSearchConfig } from 'core/search/knowledge-config.bicep'

param location string
param environmentName string
param resourceGroupName string
param accountName string
param searchServiceName string
param containerRegistryName string
param chatModel object
param embeddingModel object
param projectName string = 'program-coordinator'
param containerRegistrySku string = 'Basic'
param searchSku string = 'basic'
param knowledgeSearch KnowledgeSearchConfig = { mode: 'disabled' }
param knowledgeSetupPrincipalId string = ''
param knowledgeSetupPrincipalType string = 'User'
param memoryStoreName string = 'program-coordinator-private'
param localPrincipalId string = ''
param localPrincipalType string = 'User'
param deploymentSetupPrincipalId string = ''
param deploymentSetupPrincipalType string = 'User'
param hostedRuntimePrincipalId string = ''
param hostedAuthVaultName string = ''
param readIndexNamesJson string = '[]'
param continuationIndexName string = 'autopilot-continuations'
param continuationPrincipalId string = ''
param continuationPrincipalType string = 'User'
param continuationSetupPrincipalId string = ''
param continuationSetupPrincipalType string = 'User'
param registryPublisherPrincipalId string = ''
param registryPublisherPrincipalType string = 'User'
param registryBuildPrincipalId string = ''
param registryBuildPrincipalType string = 'User'

resource group 'Microsoft.Resources/resourceGroups@2025-04-01' = {
  name: resourceGroupName
  location: location
  tags: {
    'azd-env-name': environmentName
  }
}

module foundation 'main.bicep' = {
  name: 'autopilot-foundation'
  scope: group
  params: {
    location: location
    accountName: accountName
    projectName: projectName
    searchServiceName: searchServiceName
    containerRegistryName: containerRegistryName
    containerRegistrySku: containerRegistrySku
    chatModel: chatModel
    embeddingModel: embeddingModel
    searchSku: searchSku
    knowledgeSearch: knowledgeSearch
    knowledgeSetupPrincipalId: knowledgeSetupPrincipalId
    knowledgeSetupPrincipalType: knowledgeSetupPrincipalType
    memoryStoreName: memoryStoreName
    localPrincipalId: localPrincipalId
    localPrincipalType: localPrincipalType
    deploymentSetupPrincipalId: deploymentSetupPrincipalId
    deploymentSetupPrincipalType: deploymentSetupPrincipalType
    hostedRuntimePrincipalId: hostedRuntimePrincipalId
    hostedAuthVaultName: hostedAuthVaultName
    readIndexNamesJson: readIndexNamesJson
    continuationIndexName: continuationIndexName
    continuationPrincipalId: continuationPrincipalId
    continuationPrincipalType: continuationPrincipalType
    continuationSetupPrincipalId: continuationSetupPrincipalId
    continuationSetupPrincipalType: continuationSetupPrincipalType
    registryPublisherPrincipalId: registryPublisherPrincipalId
    registryPublisherPrincipalType: registryPublisherPrincipalType
    registryBuildPrincipalId: registryBuildPrincipalId
    registryBuildPrincipalType: registryBuildPrincipalType
    tags: {
      'azd-env-name': environmentName
    }
  }
}

output AZURE_RESOURCE_GROUP string = group.name
output FOUNDRY_PROJECT_ENDPOINT string = foundation.outputs.FOUNDRY_PROJECT_ENDPOINT
output FOUNDRY_MEMORY_STORE_NAME string = foundation.outputs.FOUNDRY_MEMORY_STORE_NAME
output MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME string = foundation.outputs.MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME
output MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME string = foundation.outputs.MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME
output AZURE_AI_SEARCH_ENDPOINT string = foundation.outputs.AZURE_AI_SEARCH_ENDPOINT
output KNOWLEDGE_SEARCH_MODE string = foundation.outputs.KNOWLEDGE_SEARCH_MODE
output KNOWLEDGE_SEARCH_SKU string = foundation.outputs.KNOWLEDGE_SEARCH_SKU
output KNOWLEDGE_SEARCH_LOCATION string = foundation.outputs.KNOWLEDGE_SEARCH_LOCATION
output KNOWLEDGE_RETRIEVAL_PLAN string = foundation.outputs.KNOWLEDGE_RETRIEVAL_PLAN
output KNOWLEDGE_SEARCH_ARM_API_VERSION string = foundation.outputs.KNOWLEDGE_SEARCH_ARM_API_VERSION
output KNOWLEDGE_SEARCH_DATA_API_VERSION string = foundation.outputs.KNOWLEDGE_SEARCH_DATA_API_VERSION
output AUTOPILOT_STATE_INDEX string = foundation.outputs.AUTOPILOT_STATE_INDEX
output AUTOPILOT_READ_INDEX_NAMES_JSON string = foundation.outputs.AUTOPILOT_READ_INDEX_NAMES_JSON
output HOSTED_RUNTIME_PRINCIPAL_ID string = foundation.outputs.HOSTED_RUNTIME_PRINCIPAL_ID
output HOSTED_AUTH_VAULT_NAME string = foundation.outputs.HOSTED_AUTH_VAULT_NAME
output AZURE_AI_SEARCH_CONNECTION_NAME string = foundation.outputs.AZURE_AI_SEARCH_CONNECTION_NAME
output AZURE_AI_SEARCH_CONNECTION_ID string = foundation.outputs.AZURE_AI_SEARCH_CONNECTION_ID
output AZURE_CONTAINER_REGISTRY_NAME string = foundation.outputs.AZURE_CONTAINER_REGISTRY_NAME
output AZURE_CONTAINER_REGISTRY_ENDPOINT string = foundation.outputs.AZURE_CONTAINER_REGISTRY_ENDPOINT
output AZURE_CONTAINER_REGISTRY_RESOURCE_ID string = foundation.outputs.AZURE_CONTAINER_REGISTRY_RESOURCE_ID
output AZURE_CONTAINER_REGISTRY_CONNECTION_NAME string = foundation.outputs.AZURE_CONTAINER_REGISTRY_CONNECTION_NAME
output AZURE_CONTAINER_REGISTRY_CONNECTION_ID string = foundation.outputs.AZURE_CONTAINER_REGISTRY_CONNECTION_ID
output AZURE_CLIENT_ID string = foundation.outputs.AZURE_CLIENT_ID
output runtimeIdentityResourceId string = foundation.outputs.runtimeIdentityResourceId
output runtimeIdentityPrincipalId string = foundation.outputs.runtimeIdentityPrincipalId
output foundryAccountId string = foundation.outputs.foundryAccountId
output foundryProjectId string = foundation.outputs.foundryProjectId
output searchServiceId string = foundation.outputs.searchServiceId
output applicationInsightsResourceId string = foundation.outputs.applicationInsightsResourceId
output logAnalyticsWorkspaceId string = foundation.outputs.logAnalyticsWorkspaceId
