variable "aws_region" {
  description = "AWS region to deploy into"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment (dev / staging / prod)"
  type        = string
  default     = "dev"
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod"
  }
}

variable "bedrock_model_id" {
  description = "Amazon Bedrock model ID for LLM inference"
  type        = string
  default     = "us.anthropic.claude-sonnet-4-20250514-v1:0"
}

variable "memory_ttl_seconds" {
  description = "DynamoDB episodic memory TTL in seconds (default 1 hour)"
  type        = number
  default     = 3600
}

variable "lambda_timeout" {
  description = "Default Lambda function timeout in seconds"
  type        = number
  default     = 60
}

variable "lambda_memory_mb" {
  description = "Default Lambda function memory allocation in MB"
  type        = number
  default     = 512
}
