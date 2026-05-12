# ============================================================================
# Module: stepfunctions
# Resources: Step Functions state machine (agent workflow)
# ============================================================================

resource "aws_sfn_state_machine" "agent_workflow" {
  name     = "self-learning-agent-${var.environment}"
  role_arn = var.sfn_role_arn

  definition = jsonencode({
    Comment = "Self-Learning Agent Workflow — no fine-tuning"
    StartAt = "BuildContext"
    States = {

      BuildContext = {
        Type     = "Task"
        Resource = var.context_builder_arn
        Next     = "RunReasoningEngine"
        Retry = [{
          ErrorEquals     = ["Lambda.ServiceException", "Lambda.TooManyRequestsException", "Lambda.SdkClientException"]
          IntervalSeconds = 2
          MaxAttempts     = 3
          BackoffRate     = 2
        }]
        Catch = [{
          ErrorEquals = ["States.ALL"]
          Next        = "HandleError"
        }]
      }

      RunReasoningEngine = {
        Type     = "Task"
        Resource = var.reasoning_engine_arn
        Next     = "HandleResponse"
        TimeoutSeconds = 120
        Retry = [{
          ErrorEquals     = ["Lambda.ServiceException"]
          IntervalSeconds = 3
          MaxAttempts     = 2
          BackoffRate     = 2
        }]
        Catch = [{
          ErrorEquals = ["States.ALL"]
          Next        = "HandleError"
        }]
      }

      HandleResponse = {
        Type     = "Task"
        Resource = var.response_handler_arn
        Next     = "HasLearnings"
        Catch = [{
          ErrorEquals = ["States.ALL"]
          Next        = "HandleError"
        }]
      }

      HasLearnings = {
        Type = "Choice"
        Choices = [{
          Variable      = "$.has_learnings"
          BooleanEquals = true
          Next          = "UpdateKnowledge"
        }]
        Default = "Done"
      }

      UpdateKnowledge = {
        Type     = "Task"
        Resource = var.knowledge_updater_arn
        Next     = "Done"
        Retry = [{
          ErrorEquals     = ["Lambda.ServiceException"]
          IntervalSeconds = 5
          MaxAttempts     = 2
          BackoffRate     = 2
        }]
        Catch = [{
          ErrorEquals = ["States.ALL"]
          Next        = "Done"   # non-fatal — learning update failure doesn't block response
        }]
      }

      HandleError = {
        Type = "Fail"
        Error = "AgentWorkflowError"
        Cause = "An error occurred in the agent workflow. Check CloudWatch Logs."
      }

      Done = {
        Type = "Succeed"
      }
    }
  })
}
