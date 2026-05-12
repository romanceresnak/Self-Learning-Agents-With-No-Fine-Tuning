# ============================================================================
# Module: bedrock
# Resources: Knowledge Base, OpenSearch Serverless collection, Data Source
# ============================================================================

# ── IAM role for Bedrock KB ───────────────────────────────────────────────────
resource "aws_iam_role" "bedrock_kb" {
  name = "bedrock-kb-role-${var.environment}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "bedrock.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "bedrock_kb_s3" {
  role = aws_iam_role.bedrock_kb.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:ListBucket"]
        Resource = [var.kb_source_bucket_arn, "${var.kb_source_bucket_arn}/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel"]
        Resource = "arn:aws:bedrock:${var.aws_region}::foundation-model/amazon.titan-embed-text-v2:0"
      },
      {
        Effect   = "Allow"
        Action   = ["aoss:APIAccessAll"]
        Resource = "arn:aws:aoss:${var.aws_region}:*:collection/*"
      }
    ]
  })
}

# ── OpenSearch Serverless — vector store ──────────────────────────────────────
resource "aws_opensearchserverless_security_policy" "kb_encryption" {
  name = "agent-kb-enc-${var.environment}"
  type = "encryption"
  policy = jsonencode({
    Rules       = [{ ResourceType = "collection", Resource = ["collection/agent-kb-${var.environment}"] }]
    AWSOwnedKey = true
  })
}

resource "aws_opensearchserverless_security_policy" "kb_network" {
  name = "agent-kb-net-${var.environment}"
  type = "network"
  policy = jsonencode([{
    Rules = [
      { ResourceType = "collection", Resource = ["collection/agent-kb-${var.environment}"] },
      { ResourceType = "dashboard",  Resource = ["collection/agent-kb-${var.environment}"] }
    ]
    AllowFromPublic = true
  }])
}

resource "aws_opensearchserverless_access_policy" "kb_access" {
  name = "agent-kb-access-${var.environment}"
  type = "data"
  policy = jsonencode([{
    Rules = [
      {
        ResourceType = "index"
        Resource     = ["index/agent-kb-${var.environment}/*"]
        Permission   = ["aoss:CreateIndex", "aoss:DeleteIndex", "aoss:UpdateIndex", "aoss:DescribeIndex", "aoss:ReadDocument", "aoss:WriteDocument"]
      },
      {
        ResourceType = "collection"
        Resource     = ["collection/agent-kb-${var.environment}"]
        Permission   = ["aoss:CreateCollectionItems"]
      }
    ]
    Principal = [aws_iam_role.bedrock_kb.arn]
  }])
}

resource "aws_opensearchserverless_collection" "kb_collection" {
  name = "agent-kb-${var.environment}"
  type = "VECTORSEARCH"

  depends_on = [
    aws_opensearchserverless_security_policy.kb_encryption,
    aws_opensearchserverless_security_policy.kb_network,
    aws_opensearchserverless_access_policy.kb_access,
  ]
}

# ── Bedrock Knowledge Base ────────────────────────────────────────────────────
resource "aws_bedrockagent_knowledge_base" "agent_kb" {
  name     = "self-learning-agent-kb-${var.environment}"
  role_arn = aws_iam_role.bedrock_kb.arn

  knowledge_base_configuration {
    type = "VECTOR"
    vector_knowledge_base_configuration {
      embedding_model_arn = "arn:aws:bedrock:${var.aws_region}::foundation-model/amazon.titan-embed-text-v2:0"
    }
  }

  storage_configuration {
    type = "OPENSEARCH_SERVERLESS"
    opensearch_serverless_configuration {
      collection_arn    = aws_opensearchserverless_collection.kb_collection.arn
      vector_index_name = "agent-kb-index"
      field_mapping {
        vector_field   = "embedding"
        text_field     = "text"
        metadata_field = "metadata"
      }
    }
  }

  depends_on = [aws_opensearchserverless_collection.kb_collection]
}

# ── Bedrock Data Source (S3) ──────────────────────────────────────────────────
resource "aws_bedrockagent_data_source" "s3_source" {
  knowledge_base_id = aws_bedrockagent_knowledge_base.agent_kb.id
  name              = "agent-s3-source-${var.environment}"

  data_source_configuration {
    type = "S3"
    s3_configuration {
      bucket_arn = var.kb_source_bucket_arn
    }
  }

  vector_ingestion_configuration {
    chunking_configuration {
      chunking_strategy = "FIXED_SIZE"
      fixed_size_chunking_configuration {
        max_tokens         = 512
        overlap_percentage = 20
      }
    }
  }
}
