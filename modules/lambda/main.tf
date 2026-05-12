# ============================================================================
# Module: lambda
# Resources: 6 Lambda functions + SQS event source mapping
# ============================================================================

data "archive_file" "lambda_zip" {
  type        = "zip"
  source_file = "${path.module}/agent_core.py"
  output_path = "${path.module}/.build/agent_core.zip"
}

locals {
  common_env = {
    MEMORY_TABLE          = var.memory_table_name
    HISTORY_BUCKET        = var.history_bucket_name
    KB_SOURCE_BUCKET      = var.kb_source_bucket_name
    BEDROCK_KB_ID         = var.bedrock_kb_id
    KB_DATA_SOURCE_ID     = var.kb_data_source_id
    BEDROCK_MODEL_ID      = var.bedrock_model_id
    CACHE_TTL_SECONDS     = tostring(var.memory_ttl_seconds)
    STATE_MACHINE_ARN     = var.state_machine_arn
  }
}

# ── 1. Dispatcher ─────────────────────────────────────────────────────────────
resource "aws_lambda_function" "dispatcher" {
  function_name    = "agent-dispatcher-${var.environment}"
  role             = var.lambda_role_arn
  handler          = "agent_core.dispatcher_handler"
  runtime          = "python3.12"
  timeout          = var.lambda_timeout
  memory_size      = var.lambda_memory_mb
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  environment { variables = local.common_env }
}

resource "aws_cloudwatch_log_group" "dispatcher" {
  name              = "/aws/lambda/${aws_lambda_function.dispatcher.function_name}"
  retention_in_days = 14
}

# ── 2. Context Builder ────────────────────────────────────────────────────────
resource "aws_lambda_function" "context_builder" {
  function_name    = "agent-context-builder-${var.environment}"
  role             = var.lambda_role_arn
  handler          = "agent_core.context_builder_handler"
  runtime          = "python3.12"
  timeout          = var.lambda_timeout
  memory_size      = var.lambda_memory_mb
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  environment { variables = local.common_env }
}

resource "aws_cloudwatch_log_group" "context_builder" {
  name              = "/aws/lambda/${aws_lambda_function.context_builder.function_name}"
  retention_in_days = 14
}

# ── 3. Reasoning Engine ───────────────────────────────────────────────────────
resource "aws_lambda_function" "reasoning_engine" {
  function_name    = "agent-reasoning-engine-${var.environment}"
  role             = var.lambda_role_arn
  handler          = "agent_core.reasoning_engine_handler"
  runtime          = "python3.12"
  timeout          = 120        # multi-step ReAct loop needs more time
  memory_size      = 1024       # faster cold start + better JSON throughput
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  environment { variables = local.common_env }
}

resource "aws_cloudwatch_log_group" "reasoning_engine" {
  name              = "/aws/lambda/${aws_lambda_function.reasoning_engine.function_name}"
  retention_in_days = 14
}

# ── 4. Response Handler ───────────────────────────────────────────────────────
resource "aws_lambda_function" "response_handler" {
  function_name    = "agent-response-handler-${var.environment}"
  role             = var.lambda_role_arn
  handler          = "agent_core.response_handler"
  runtime          = "python3.12"
  timeout          = var.lambda_timeout
  memory_size      = var.lambda_memory_mb
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  environment { variables = local.common_env }
}

resource "aws_cloudwatch_log_group" "response_handler" {
  name              = "/aws/lambda/${aws_lambda_function.response_handler.function_name}"
  retention_in_days = 14
}

# ── 5. Evaluator ──────────────────────────────────────────────────────────────
resource "aws_lambda_function" "evaluator" {
  function_name    = "agent-evaluator-${var.environment}"
  role             = var.lambda_role_arn
  handler          = "agent_core.evaluator_handler"
  runtime          = "python3.12"
  timeout          = var.lambda_timeout
  memory_size      = var.lambda_memory_mb
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  environment { variables = local.common_env }
}

resource "aws_cloudwatch_log_group" "evaluator" {
  name              = "/aws/lambda/${aws_lambda_function.evaluator.function_name}"
  retention_in_days = 14
}

# ── 6. Knowledge Updater ──────────────────────────────────────────────────────
resource "aws_lambda_function" "knowledge_updater" {
  function_name    = "agent-knowledge-updater-${var.environment}"
  role             = var.lambda_role_arn
  handler          = "agent_core.knowledge_updater_handler"
  runtime          = "python3.12"
  timeout          = var.lambda_timeout
  memory_size      = var.lambda_memory_mb
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  environment { variables = local.common_env }
}

resource "aws_cloudwatch_log_group" "knowledge_updater" {
  name              = "/aws/lambda/${aws_lambda_function.knowledge_updater.function_name}"
  retention_in_days = 14
}

# ── SQS → Dispatcher trigger ──────────────────────────────────────────────────
resource "aws_lambda_event_source_mapping" "sqs_to_dispatcher" {
  event_source_arn = var.input_queue_arn
  function_name    = aws_lambda_function.dispatcher.arn
  batch_size       = 1
}
