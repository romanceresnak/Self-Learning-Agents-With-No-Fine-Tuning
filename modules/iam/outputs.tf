output "lambda_role_arn" {
  value = aws_iam_role.lambda_exec.arn
}

output "lambda_role_name" {
  value = aws_iam_role.lambda_exec.name
}

output "sfn_role_arn" {
  value = aws_iam_role.sfn_exec.arn
}

output "eventbridge_role_arn" {
  value = aws_iam_role.eventbridge_exec.arn
}
