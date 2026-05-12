variable "environment" { type = string }
variable "aws_region" { type = string }
variable "lambda_role_arn" { type = string }
variable "lambda_timeout" {
  type    = number
  default = 60
}
variable "lambda_memory_mb" {
  type    = number
  default = 512
}
variable "bedrock_model_id" { type = string }
variable "memory_table_name" { type = string }
variable "history_bucket_name" { type = string }
variable "kb_source_bucket_name" { type = string }
variable "bedrock_kb_id" { type = string }
variable "kb_data_source_id" { type = string }
variable "input_queue_arn" { type = string }
variable "memory_ttl_seconds" {
  type    = number
  default = 3600
}
variable "state_machine_arn" { type = string }
