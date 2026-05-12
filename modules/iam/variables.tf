variable "environment" {
  type = string
}

variable "aws_region" {
  type = string
}

variable "memory_table_arn" {
  type = string
}

variable "history_bucket_arn" {
  type = string
}

variable "kb_source_bucket_arn" {
  type = string
}

variable "input_queue_arn" {
  type = string
}

variable "state_machine_arn_placeholder" {
  description = "ARN pattern for the Step Functions state machine (used before SFN is created)"
  type        = string
}

variable "lambda_arns_for_sfn" {
  description = "List of Lambda ARNs that Step Functions is allowed to invoke"
  type        = list(string)
  default     = ["*"]
}
