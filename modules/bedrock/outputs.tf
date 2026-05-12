output "knowledge_base_id" {
  value = aws_bedrockagent_knowledge_base.agent_kb.id
}

output "knowledge_base_arn" {
  value = aws_bedrockagent_knowledge_base.agent_kb.arn
}

output "data_source_id" {
  value = aws_bedrockagent_data_source.s3_source.data_source_id
}

output "opensearch_collection_endpoint" {
  value = aws_opensearchserverless_collection.kb_collection.collection_endpoint
}
