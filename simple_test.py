#!/usr/bin/env python3
import requests
import json
import time

API_ENDPOINT = "https://82a1bj5iie.execute-api.us-east-1.amazonaws.com/dev/chat"

print("Testing self-learning agent API...")
print("=" * 60)

# Test message
message = "Hello! What is AWS Lambda?"

payload = {"message": message}

print(f"\nSending: {message}")
print(f"Payload: {json.dumps(payload, indent=2)}")

try:
    response = requests.post(
        API_ENDPOINT,
        json=payload,
        headers={
            "Content-Type": "application/json"
        },
        timeout=30
    )

    print(f"\nStatus Code: {response.status_code}")
    print(f"Response Headers: {dict(response.headers)}")
    print(f"\nResponse Body:")
    print(response.text)

    if response.status_code == 200:
        try:
            data = response.json()
            print(f"\nParsed JSON:")
            print(json.dumps(data, indent=2))
        except:
            print("Could not parse as JSON")
    else:
        print(f"\nError: {response.status_code}")

except Exception as e:
    print(f"\nException: {str(e)}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
