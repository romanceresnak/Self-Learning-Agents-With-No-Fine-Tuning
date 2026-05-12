output "api_endpoint" {
  description = "POST /chat — send {session_id, message}"
  value       = module.apigw.api_endpoint
}

output "state_machine_arn" {
  description = "Step Functions state machine ARN"
  value       = module.stepfunctions.state_machine_arn
}

output "knowledge_base_id" {
  description = "Bedrock Knowledge Base ID"
  value       = module.bedrock.knowledge_base_id
}

output "memory_table_name" {
  description = "DynamoDB episodic memory table"
  value       = module.storage.memory_table_name
}

output "kb_source_bucket" {
  description = "S3 bucket for Knowledge Base source documents"
  value       = module.storage.kb_source_bucket_name
}

output "history_bucket" {
  description = "S3 bucket for long-term interaction history"
  value       = module.storage.history_bucket_name
}
