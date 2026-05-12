# ============================================================================
# Root Module — AWS Self-Learning Agent
# Build Self-Learning Agents With No Fine-Tuning
# ============================================================================
# Module dependency graph:
#
#   storage ──┐
#   iam    ──►├──► lambda ──► stepfunctions ──► apigw
#   bedrock ──┘               eventbridge
#
# Usage:
#   terraform init
#   terraform plan  -var="environment=dev"
#   terraform apply -var="environment=dev" -auto-approve
# ============================================================================

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.50"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }
}

provider "aws" {
  region = var.aws_region
  default_tags {
    tags = {
      Project     = "self-learning-agent"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}

# Get current AWS account ID to construct state machine ARN
data "aws_caller_identity" "current" {}

# ────────────────────────────────────────────────────────────────────────────
# Module: Storage
# Creates: DynamoDB, S3 (history + KB source), SQS
# ────────────────────────────────────────────────────────────────────────────
module "storage" {
  source = "./modules/storage"

  environment        = var.environment
  memory_ttl_seconds = var.memory_ttl_seconds
}

# ────────────────────────────────────────────────────────────────────────────
# Module: Bedrock Knowledge Base
# Creates: KB, OpenSearch Serverless collection, Data Source
# Depends on: storage (kb_source_bucket_arn)
# ────────────────────────────────────────────────────────────────────────────
module "bedrock" {
  source = "./modules/bedrock"

  environment          = var.environment
  aws_region           = var.aws_region
  kb_source_bucket_arn = module.storage.kb_source_bucket_arn
}

# ────────────────────────────────────────────────────────────────────────────
# Module: IAM
# Creates: Lambda execution role + SFN execution role
# Depends on: storage, bedrock (for scoped permissions)
# ────────────────────────────────────────────────────────────────────────────
module "iam" {
  source = "./modules/iam"

  environment              = var.environment
  aws_region               = var.aws_region
  memory_table_arn         = module.storage.memory_table_arn
  history_bucket_arn       = module.storage.history_bucket_arn
  kb_source_bucket_arn     = module.storage.kb_source_bucket_arn
  input_queue_arn          = module.storage.input_queue_arn
  state_machine_arn_placeholder = "arn:aws:states:${var.aws_region}:*:stateMachine:self-learning-agent-${var.environment}"
}

# ────────────────────────────────────────────────────────────────────────────
# Module: Lambda functions (all 6)
# Depends on: iam, storage, bedrock
# ────────────────────────────────────────────────────────────────────────────
module "lambda" {
  source = "./modules/lambda"

  environment          = var.environment
  aws_region           = var.aws_region
  lambda_role_arn      = module.iam.lambda_role_arn
  lambda_timeout       = var.lambda_timeout
  lambda_memory_mb     = var.lambda_memory_mb
  bedrock_model_id     = var.bedrock_model_id
  memory_table_name    = module.storage.memory_table_name
  history_bucket_name  = module.storage.history_bucket_name
  kb_source_bucket_name = module.storage.kb_source_bucket_name
  bedrock_kb_id        = module.bedrock.knowledge_base_id
  kb_data_source_id    = module.bedrock.data_source_id
  input_queue_arn      = module.storage.input_queue_arn
  memory_ttl_seconds   = var.memory_ttl_seconds

  # State machine ARN is a circular dependency — construct it using known naming convention
  # The actual state machine name is defined in modules/stepfunctions/main.tf
  state_machine_arn    = "arn:aws:states:${var.aws_region}:${data.aws_caller_identity.current.account_id}:stateMachine:self-learning-agent-${var.environment}"
}

# ────────────────────────────────────────────────────────────────────────────
# Module: Step Functions
# Creates: Workflow state machine
# Depends on: lambda, iam
# ────────────────────────────────────────────────────────────────────────────
module "stepfunctions" {
  source = "./modules/stepfunctions"

  environment               = var.environment
  sfn_role_arn              = module.iam.sfn_role_arn
  context_builder_arn       = module.lambda.context_builder_arn
  reasoning_engine_arn      = module.lambda.reasoning_engine_arn
  response_handler_arn      = module.lambda.response_handler_arn
  evaluator_arn             = module.lambda.evaluator_arn
  knowledge_updater_arn     = module.lambda.knowledge_updater_arn
}

# ────────────────────────────────────────────────────────────────────────────
# Module: EventBridge
# Creates: Scheduled rules (nightly eval, KB sync)
# Depends on: lambda
# ────────────────────────────────────────────────────────────────────────────
module "eventbridge" {
  source = "./modules/eventbridge"

  environment      = var.environment
  evaluator_arn    = module.lambda.evaluator_arn
  evaluator_name   = module.lambda.evaluator_name
}

# ────────────────────────────────────────────────────────────────────────────
# Module: API Gateway
# Creates: REST API → Dispatcher Lambda
# Depends on: lambda
# ────────────────────────────────────────────────────────────────────────────
module "apigw" {
  source = "./modules/apigw"

  environment      = var.environment
  dispatcher_arn   = module.lambda.dispatcher_arn
  dispatcher_name  = module.lambda.dispatcher_name
}
