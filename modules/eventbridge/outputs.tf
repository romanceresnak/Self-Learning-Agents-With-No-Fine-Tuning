output "daily_eval_rule_arn" {
  value = aws_cloudwatch_event_rule.daily_eval.arn
}

output "weekly_kb_check_rule_arn" {
  value = aws_cloudwatch_event_rule.weekly_kb_check.arn
}
