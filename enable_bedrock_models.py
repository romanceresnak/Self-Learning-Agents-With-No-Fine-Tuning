#!/usr/bin/env python3
"""
Enable access to Bedrock models
"""
import boto3
import json

bedrock = boto3.client('bedrock', region_name='us-east-1')

# Models to request access for
models_to_enable = [
    "anthropic.claude-3-haiku-20240307-v1:0",
    "anthropic.claude-sonnet-4-20250514-v1:0",
    "anthropic.claude-sonnet-4-5-20250929-v1:0",
]

print("Requesting access to Bedrock models...")
print("=" * 60)

for model_id in models_to_enable:
    try:
        # Try to get current model access
        response = bedrock.get_foundation_model(modelIdentifier=model_id)
        print(f"\n✅ Model: {model_id}")
        print(f"   Name: {response.get('modelDetails', {}).get('modelName', 'N/A')}")
        print(f"   Status: Available")

    except bedrock.exceptions.ResourceNotFoundException:
        print(f"\n❌ Model not found: {model_id}")
    except Exception as e:
        print(f"\n⚠️  Model: {model_id}")
        print(f"   Error: {str(e)}")

print("\n" + "=" * 60)
print("\nNote: Model access must be requested through the AWS Console:")
print("https://console.aws.amazon.com/bedrock/home?region=us-east-1#/modelaccess")
print("\nSteps:")
print("1. Click 'Manage model access'")
print("2. Select the Anthropic models you want")
print("3. Click 'Request model access'")
print("4. Wait for approval (usually instant for Claude models)")
print("=" * 60)
