output "dispatcher_arn"        { value = aws_lambda_function.dispatcher.arn }
output "dispatcher_name"       { value = aws_lambda_function.dispatcher.function_name }
output "context_builder_arn"   { value = aws_lambda_function.context_builder.arn }
output "reasoning_engine_arn"  { value = aws_lambda_function.reasoning_engine.arn }
output "response_handler_arn"  { value = aws_lambda_function.response_handler.arn }
output "evaluator_arn"         { value = aws_lambda_function.evaluator.arn }
output "evaluator_name"        { value = aws_lambda_function.evaluator.function_name }
output "knowledge_updater_arn" { value = aws_lambda_function.knowledge_updater.arn }

output "all_arns" {
  description = "All Lambda ARNs — passed to SFN IAM policy"
  value = [
    aws_lambda_function.context_builder.arn,
    aws_lambda_function.reasoning_engine.arn,
    aws_lambda_function.response_handler.arn,
    aws_lambda_function.evaluator.arn,
    aws_lambda_function.knowledge_updater.arn,
  ]
}
