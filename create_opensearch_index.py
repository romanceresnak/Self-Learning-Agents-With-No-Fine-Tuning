#!/usr/bin/env python3
import boto3
import json
import sys
from opensearchpy import OpenSearch, RequestsHttpConnection
from requests_aws4auth import AWS4Auth

def create_index(endpoint, region, index_name):
    """Create OpenSearch index with vector search configuration"""

    # Get AWS credentials
    session = boto3.Session()
    credentials = session.get_credentials()

    # Create AWS4Auth for signing requests
    awsauth = AWS4Auth(
        credentials.access_key,
        credentials.secret_key,
        region,
        'aoss',
        session_token=credentials.token
    )

    # Create OpenSearch client
    client = OpenSearch(
        hosts=[{'host': endpoint.replace('https://', ''), 'port': 443}],
        http_auth=awsauth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
        timeout=30
    )

    # Index mapping for Bedrock Knowledge Base
    index_body = {
        'settings': {
            'index.knn': True
        },
        'mappings': {
            'properties': {
                'embedding': {
                    'type': 'knn_vector',
                    'dimension': 1024,
                    'method': {
                        'engine': 'faiss',
                        'name': 'hnsw',
                        'parameters': {
                            'ef_construction': 512,
                            'm': 16
                        }
                    }
                },
                'text': {
                    'type': 'text'
                },
                'metadata': {
                    'type': 'object'
                }
            }
        }
    }

    # Check if index exists
    if client.indices.exists(index=index_name):
        print(f"Index {index_name} already exists")
        return True

    # Create index
    try:
        response = client.indices.create(index=index_name, body=index_body)
        print(f"Index {index_name} created successfully: {json.dumps(response)}")
        return True
    except Exception as e:
        print(f"Error creating index: {str(e)}", file=sys.stderr)
        return False

if __name__ == '__main__':
    if len(sys.argv) != 4:
        print("Usage: create_opensearch_index.py <endpoint> <region> <index_name>")
        sys.exit(1)

    endpoint = sys.argv[1]
    region = sys.argv[2]
    index_name = sys.argv[3]

    success = create_index(endpoint, region, index_name)
    sys.exit(0 if success else 1)
