output "api_endpoint" {
  description = "Chat endpoint — POST {session_id, message}"
  value       = "${aws_api_gateway_stage.env.invoke_url}/chat"
}

output "feedback_endpoint" {
  description = "Feedback endpoint — POST {session_id, timestamp, human_score}"
  value       = "${aws_api_gateway_stage.env.invoke_url}/feedback"
}

output "rest_api_id" {
  value = aws_api_gateway_rest_api.agent_api.id
}
