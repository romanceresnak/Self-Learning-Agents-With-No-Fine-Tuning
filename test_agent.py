#!/usr/bin/env python3
"""
Test script for Self-Learning Agent
Generates sample requests to populate history bucket and test the agent
"""

import json
import time
import requests
import boto3
import sys

# API endpoint
API_ENDPOINT = "https://82a1bj5iie.execute-api.us-east-1.amazonaws.com/dev/chat"
KB_SOURCE_BUCKET = "agent-kb-source-dev-255834079310"
KNOWLEDGE_BASE_ID = "ESKF30NQ3W"
DATA_SOURCE_ID = "M6M5X1IWQP"

# Test messages to send
TEST_MESSAGES = [
    "Hello! Can you help me understand AWS Lambda pricing?",
    "What are the benefits of using serverless architectures?",
    "How does Amazon Bedrock work?",
    "Can you explain what a Step Functions state machine does?",
    "What's the difference between S3 and DynamoDB?",
    "Tell me about vector databases in AWS",
    "How do I optimize Lambda cold starts?",
    "What is the best practice for securing API Gateway endpoints?",
]

def upload_sample_knowledge():
    """Upload sample knowledge documents to KB source bucket"""
    print("\n📚 Uploading sample knowledge to S3...")

    s3 = boto3.client('s3')

    sample_docs = [
        {
            "filename": "aws-lambda-basics.txt",
            "content": """AWS Lambda Basics

AWS Lambda is a serverless compute service that runs your code in response to events and automatically manages the compute resources for you.

Key Features:
- No servers to manage
- Continuous scaling
- Subsecond metering
- Pay only for compute time

Lambda supports multiple programming languages including Python, Node.js, Java, Go, and more.

Best Practices:
1. Keep functions small and focused
2. Minimize cold starts by keeping packages lean
3. Use environment variables for configuration
4. Implement proper error handling and retries
5. Monitor with CloudWatch Logs and Metrics"""
        },
        {
            "filename": "bedrock-knowledge.txt",
            "content": """Amazon Bedrock Overview

Amazon Bedrock is a fully managed service that makes foundation models (FMs) from leading AI companies available through an API.

Key Capabilities:
- Access to multiple foundation models (Claude, Llama, Titan, etc.)
- Knowledge Bases for RAG applications
- Agents for task automation
- Fine-tuning and customization
- Built-in security and privacy

Knowledge Bases Feature:
- Vector search using OpenSearch Serverless
- Automatic document chunking and embedding
- Integration with S3 as data source
- Supports various document formats (PDF, TXT, MD, etc.)

Use Cases:
- Conversational AI and chatbots
- Content generation
- Document summarization
- Question answering systems"""
        },
        {
            "filename": "step-functions-guide.txt",
            "content": """AWS Step Functions Guide

Step Functions is a serverless orchestration service that lets you coordinate multiple AWS services into serverless workflows.

Components:
- State Machine: The workflow definition
- States: Individual steps (Task, Choice, Parallel, Wait, etc.)
- Transitions: Connections between states

State Types:
1. Task - Performs work (Lambda, ECS, Batch, etc.)
2. Choice - Conditional branching
3. Parallel - Execute branches in parallel
4. Wait - Delay execution
5. Success/Fail - Terminal states

Benefits:
- Visual workflow design
- Built-in error handling and retries
- Automatic logging and monitoring
- Integration with 200+ AWS services

Common Patterns:
- Sequential processing
- Parallel execution
- Error handling with retry and catch
- Human approval workflows"""
        },
        {
            "filename": "dynamodb-vs-s3.txt",
            "content": """DynamoDB vs S3 Comparison

Amazon DynamoDB:
- NoSQL database service
- Single-digit millisecond latency
- Fully managed with automatic scaling
- Key-value and document data models
- Support for transactions
- Best for: Structured data, real-time applications, gaming leaderboards, IoT

Amazon S3:
- Object storage service
- Stores files and objects up to 5TB
- 99.999999999% (11 9's) durability
- Supports versioning and lifecycle policies
- Best for: Static files, backups, data lakes, content distribution

When to use DynamoDB:
- Need low-latency reads/writes
- Structured data with known access patterns
- Real-time analytics
- Session management

When to use S3:
- Large files or media content
- Archival and backup
- Data lake storage
- Static website hosting"""
        }
    ]

    for doc in sample_docs:
        try:
            s3.put_object(
                Bucket=KB_SOURCE_BUCKET,
                Key=doc["filename"],
                Body=doc["content"].encode('utf-8'),
                ContentType='text/plain'
            )
            print(f"  ✅ Uploaded: {doc['filename']}")
        except Exception as e:
            print(f"  ❌ Error uploading {doc['filename']}: {str(e)}")


def sync_knowledge_base():
    """Trigger Knowledge Base synchronization"""
    print("\n🔄 Starting Knowledge Base ingestion job...")

    bedrock_agent = boto3.client('bedrock-agent')

    try:
        response = bedrock_agent.start_ingestion_job(
            knowledgeBaseId=KNOWLEDGE_BASE_ID,
            dataSourceId=DATA_SOURCE_ID
        )

        ingestion_job_id = response['ingestionJob']['ingestionJobId']
        print(f"  ✅ Ingestion job started: {ingestion_job_id}")
        print(f"  ⏳ This may take a few minutes to complete...")

        return ingestion_job_id
    except Exception as e:
        print(f"  ❌ Error starting ingestion: {str(e)}")
        return None


def send_test_message(message, session_id=None):
    """Send a test message to the agent API"""
    payload = {"message": message}
    if session_id:
        payload["session_id"] = session_id

    try:
        response = requests.post(
            API_ENDPOINT,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )

        if response.status_code == 200:
            result = response.json()
            print(f"  ✅ Success: {result.get('session_id', 'N/A')}")
            return result.get('session_id')
        else:
            print(f"  ❌ Error {response.status_code}: {response.text}")
            return None
    except Exception as e:
        print(f"  ❌ Request failed: {str(e)}")
        return None


def run_conversation_test():
    """Run a multi-turn conversation test"""
    print("\n💬 Starting conversation test...")

    session_id = None

    for i, message in enumerate(TEST_MESSAGES, 1):
        print(f"\n[Message {i}/{len(TEST_MESSAGES)}]")
        print(f"  📤 {message}")
        session_id = send_test_message(message, session_id)

        if i < len(TEST_MESSAGES):
            time.sleep(3)  # Wait between messages


def check_s3_history():
    """Check if history is being saved to S3"""
    print("\n📊 Checking S3 history bucket...")

    s3 = boto3.client('s3')
    history_bucket = "agent-history-dev-255834079310"

    try:
        response = s3.list_objects_v2(
            Bucket=history_bucket,
            MaxKeys=10
        )

        objects = response.get('Contents', [])
        print(f"  Found {len(objects)} objects in history bucket")

        for obj in objects[:5]:
            print(f"    📄 {obj['Key']} ({obj['Size']} bytes)")

    except Exception as e:
        print(f"  ❌ Error checking bucket: {str(e)}")


def main():
    print("=" * 70)
    print("🤖 Self-Learning Agent Test Script")
    print("=" * 70)

    # Step 1: Upload knowledge
    upload_sample_knowledge()

    # Step 2: Sync Knowledge Base
    ingestion_job_id = sync_knowledge_base()

    # Step 3: Wait a bit for sync to start
    if ingestion_job_id:
        print("\n⏳ Waiting 10 seconds for ingestion to start...")
        time.sleep(10)

    # Step 4: Send test messages
    run_conversation_test()

    # Step 5: Check results
    print("\n" + "=" * 70)
    check_s3_history()

    print("\n" + "=" * 70)
    print("✅ Test completed!")
    print(f"\n📊 View results:")
    print(f"  - S3 History: https://s3.console.aws.amazon.com/s3/buckets/agent-history-dev-255834079310")
    print(f"  - DynamoDB: https://console.aws.amazon.com/dynamodbv2/home#item-explorer?table=agent-episodic-memory-dev")
    print(f"  - CloudWatch Logs: https://console.aws.amazon.com/cloudwatch/home#logsV2:log-groups")
    print(f"  - Step Functions: https://console.aws.amazon.com/states/home#/statemachines")
    print("=" * 70)


if __name__ == "__main__":
    main()
