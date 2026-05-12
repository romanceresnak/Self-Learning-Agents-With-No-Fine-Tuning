output "memory_table_name" {
  value = aws_dynamodb_table.episodic_memory.name
}

output "memory_table_arn" {
  value = aws_dynamodb_table.episodic_memory.arn
}

output "history_bucket_name" {
  value = aws_s3_bucket.history.bucket
}

output "history_bucket_arn" {
  value = aws_s3_bucket.history.arn
}

output "kb_source_bucket_name" {
  value = aws_s3_bucket.kb_source.bucket
}

output "kb_source_bucket_arn" {
  value = aws_s3_bucket.kb_source.arn
}

output "input_queue_arn" {
  value = aws_sqs_queue.input_queue.arn
}

output "input_queue_url" {
  value = aws_sqs_queue.input_queue.url
}
