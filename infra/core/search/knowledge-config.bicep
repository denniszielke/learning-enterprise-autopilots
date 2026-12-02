@export()
@sealed()
type NativeSearchConfig = {
  mode: 'native'
  location: 'westcentralus'
  sku: 'serverless' | 'basic' | 'standard' | 'standard2' | 'standard3'
  knowledgeRetrieval: 'standard'
  paidPlanApproved: true
  modelAccess: bool
}

@export()
@discriminator('mode')
type KnowledgeSearchConfig = {
  mode: 'disabled'
} | NativeSearchConfig
