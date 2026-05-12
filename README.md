# Self-Learning Agent Infrastructure

AWS infrastructure for a self-learning AI agent using Amazon Bedrock, Step Functions, and Knowledge Bases.

## 🏗️ Architecture

- **Claude 4.5 Sonnet** - LLM reasoning engine via Amazon Bedrock
- **Step Functions** - Agent workflow orchestration
- **Lambda Functions** (6) - Context builder, reasoning engine, response handler, evaluator, knowledge updater, dispatcher
- **Knowledge Base** - RAG with OpenSearch Serverless vector store
- **DynamoDB** - Episodic memory with TTL
- **S3** - Conversation history and knowledge documents
- **API Gateway** - REST API for chat interactions

## 📋 Prerequisites

- AWS CLI configured with credentials
- Terraform >= 1.6
- Python 3.12+
- Required Python packages: `boto3`, `requests`, `opensearch-py`, `requests-aws4auth`

## 🚀 Quick Start

### 1. Initialize Terraform

```bash
terraform init
```

### 2. Deploy Infrastructure

```bash
# Deploy with default settings (uses Claude 4.5 Sonnet CRI)
terraform apply -var="bedrock_model_id=us.anthropic.claude-sonnet-4-5-20250929-v1:0" -auto-approve
```

### 3. Create OpenSearch Index

**Important:** The OpenSearch index must be created manually before Knowledge Base ingestion:

```bash
# Get OpenSearch endpoint from Terraform output
OPENSEARCH_ENDPOINT=$(terraform state show module.bedrock.aws_opensearchserverless_collection.kb_collection | grep collection_endpoint | cut -d'"' -f2)

# Create the index
python create_opensearch_index.py "$OPENSEARCH_ENDPOINT" "us-east-1" "agent-kb-index"
```

### 4. Upload Knowledge Documents

Upload your documents to the KB source bucket:

```bash
KB_BUCKET=$(terraform output -raw kb_source_bucket)
aws s3 cp your-document.txt s3://$KB_BUCKET/
```

### 5. Start Knowledge Base Ingestion

```bash
python -c "
import boto3
client = boto3.client('bedrock-agent', region_name='us-east-1')
response = client.start_ingestion_job(
    knowledgeBaseId='$(terraform output -raw knowledge_base_id)',
    dataSourceId='$(terraform state show module.bedrock.aws_bedrockagent_data_source.s3_source | grep 'data_source_id ' | awk '{print $3}' | tr -d '\"')'
)
print(f'Ingestion job started: {response[\"ingestionJob\"][\"ingestionJobId\"]}')
"
```

## 🧪 Testing

### Simple API Test

```bash
python simple_test.py
```

### Comprehensive Agent Test

```bash
python test_agent.py
```

This will:
- Upload sample knowledge documents
- Start Knowledge Base ingestion
- Send 8 test messages to the agent
- Verify responses in S3 history bucket

## 📊 Outputs

After deployment, Terraform provides:

```
api_endpoint       - REST API endpoint for chat
knowledge_base_id  - Bedrock Knowledge Base ID
history_bucket     - S3 bucket with conversation history
kb_source_bucket   - S3 bucket for knowledge documents
memory_table_name  - DynamoDB table for episodic memory
state_machine_arn  - Step Functions state machine ARN
```

## 🔧 Configuration

### Variables

Edit `variables.tf` or pass via command line:

- `aws_region` - AWS region (default: us-east-1)
- `environment` - Environment name (default: dev)
- `bedrock_model_id` - Bedrock model ID (default: us.anthropic.claude-sonnet-4-5-20250929-v1:0)
- `memory_ttl_seconds` - DynamoDB TTL for episodic memory (default: 3600)
- `lambda_timeout` - Lambda function timeout (default: 60)
- `lambda_memory_mb` - Lambda memory allocation (default: 512)

### Enable Bedrock Models

Check which models are available:

```bash
python enable_bedrock_models.py
```

Models must be enabled in AWS Console: `https://console.aws.amazon.com/bedrock/home?region=us-east-1#/modelaccess`

## 🗂️ Project Structure

```
.
├── main.tf                       # Root Terraform configuration
├── variables.tf                  # Input variables
├── outputs.tf                    # Output values
├── modules/                      # Terraform modules
│   ├── storage/                  # DynamoDB, S3, SQS
│   ├── bedrock/                  # Knowledge Base, OpenSearch
│   ├── iam/                      # IAM roles and policies
│   ├── lambda/                   # 6 Lambda functions
│   ├── stepfunctions/            # Workflow orchestration
│   ├── eventbridge/              # Scheduled jobs
│   └── apigw/                    # REST API
├── create_opensearch_index.py    # Utility: Create OpenSearch index
├── enable_bedrock_models.py      # Utility: Check Bedrock model access
├── simple_test.py                # Test: Simple API call
└── test_agent.py                 # Test: Comprehensive agent test
```

## ⚠️ Important Notes

### OpenSearch Index Mapping

The Knowledge Base requires a specific OpenSearch mapping. The `metadata` field must be type `text`, not `object`:

```json
{
  "metadata": {
    "type": "text",
    "index": false
  }
}
```

### Terraform State

**NEVER commit `terraform.tfstate` to Git!** It contains sensitive information including:
- AWS account IDs
- Resource ARNs
- API endpoints

The `.gitignore` file is configured to exclude these files.

### Costs

This infrastructure incurs AWS costs:
- Lambda invocations
- Step Functions executions
- Bedrock model inference
- OpenSearch Serverless
- S3 storage
- DynamoDB read/write units

## 🧹 Cleanup

To destroy all resources:

```bash
terraform destroy -auto-approve
```

**Warning:** This will delete all data including conversation history and knowledge documents.

## 📝 License

This project is licensed under the MIT License.
