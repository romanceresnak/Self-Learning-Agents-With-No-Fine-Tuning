# ============================================================================
# Module: eventbridge
# Resources: Scheduled rules — nightly batch evaluator
# ============================================================================

# ── Nightly batch evaluation (02:00 UTC) ──────────────────────────────────────
resource "aws_cloudwatch_event_rule" "daily_eval" {
  name                = "agent-daily-eval-${var.environment}"
  description         = "Trigger batch evaluation of low-confidence agent responses"
  schedule_expression = "cron(0 2 * * ? *)"
}

resource "aws_cloudwatch_event_target" "daily_eval" {
  rule      = aws_cloudwatch_event_rule.daily_eval.name
  target_id = "EvaluatorLambda"
  arn       = var.evaluator_arn
  input     = jsonencode({ source = "scheduled", mode = "batch" })
}

resource "aws_lambda_permission" "eventbridge_evaluator" {
  statement_id  = "AllowEventBridgeDailyEval"
  action        = "lambda:InvokeFunction"
  function_name = var.evaluator_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.daily_eval.arn
}

# ── Weekly KB sync check (Sunday 03:00 UTC) ───────────────────────────────────
resource "aws_cloudwatch_event_rule" "weekly_kb_check" {
  name                = "agent-weekly-kb-check-${var.environment}"
  description         = "Weekly check to ensure KB is up to date"
  schedule_expression = "cron(0 3 ? * SUN *)"
}

resource "aws_cloudwatch_event_target" "weekly_kb_check" {
  rule      = aws_cloudwatch_event_rule.weekly_kb_check.name
  target_id = "EvaluatorKBCheck"
  arn       = var.evaluator_arn
  input     = jsonencode({ source = "scheduled", mode = "kb_health_check" })
}

resource "aws_lambda_permission" "eventbridge_kb_check" {
  statement_id  = "AllowEventBridgeWeeklyKBCheck"
  action        = "lambda:InvokeFunction"
  function_name = var.evaluator_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.weekly_kb_check.arn
}
