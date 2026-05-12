"""
AWS Self-Learning Agent — Core Lambda Handler
Build Self-Learning Agents With No Fine-Tuning
------------------------------------------------
Modules:
  - dispatcher_handler     → intent routing
  - context_builder        → memory retrieval
  - reasoning_engine       → ReAct prompt assembly + Bedrock call
  - response_handler       → scoring + output
  - evaluator              → feedback scoring
  - knowledge_updater      → upsert DynamoDB + Bedrock KB
"""

from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import boto3
from botocore.exceptions import ClientError

# ─── Clients ──────────────────────────────────────────────────────────────────
# AWS_REGION is reserved in Lambda, use AWS_DEFAULT_REGION or auto-detect
AWS_REGION = os.environ.get("AWS_DEFAULT_REGION") or boto3.Session().region_name

bedrock_rt = boto3.client("bedrock-runtime", region_name=AWS_REGION)
bedrock_agent = boto3.client("bedrock-agent-runtime", region_name=AWS_REGION)
dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
s3 = boto3.client("s3", region_name=AWS_REGION)

# ─── Env vars ─────────────────────────────────────────────────────────────────
MEMORY_TABLE = os.environ["MEMORY_TABLE"]          # DynamoDB table name
HISTORY_BUCKET = os.environ["HISTORY_BUCKET"]      # S3 bucket for long-term memory
KB_ID = os.environ["BEDROCK_KB_ID"]                # Bedrock Knowledge Base ID
MODEL_ID = os.environ.get(
    "BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0"
)
CACHE_TTL = int(os.environ.get("CACHE_TTL_SECONDS", "3600"))

memory_table = dynamodb.Table(MEMORY_TABLE)


# ══════════════════════════════════════════════════════════════════════════════
#  1. DISPATCHER  — intent classification & routing
# ══════════════════════════════════════════════════════════════════════════════

def dispatcher_handler(event: dict, context: Any) -> dict:
    """
    Entry-point Lambda. Classifies user intent and routes to Step Functions.
    Triggered by API Gateway or EventBridge.
    """
    body = _parse_body(event)
    session_id = body.get("session_id") or str(uuid.uuid4())
    user_input = body["message"]

    intent = _classify_intent(user_input)

    sfn = boto3.client("stepfunctions")
    execution_input = json.dumps(
        {
            "session_id": session_id,
            "user_input": user_input,
            "intent": intent,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )

    execution = sfn.start_execution(
        stateMachineArn=os.environ["STATE_MACHINE_ARN"],
        input=execution_input,
    )

    return _ok(
        {
            "session_id": session_id,
            "execution_arn": execution["executionArn"],
            "intent": intent,
        }
    )


def _classify_intent(text: str) -> str:
    """Simple rule-based intent classifier - no LLM needed for basic routing."""
    text_lower = text.lower()

    # Feedback patterns
    if any(word in text_lower for word in ['thank', 'good', 'bad', 'wrong', 'correct', 'helpful']):
        return 'feedback'

    # Question patterns
    if any(text_lower.startswith(q) for q in ['what', 'how', 'why', 'when', 'where', 'who', 'which', 'can you explain', 'tell me']):
        return 'question'

    # Task patterns
    if any(word in text_lower for word in ['create', 'build', 'make', 'generate', 'write', 'help me']):
        return 'task'

    # Clarification
    if any(word in text_lower for word in ['mean', 'clarify', 'understand', 'explain']):
        return 'clarification'

    # Default to question for queries, chitchat for greetings
    if '?' in text:
        return 'question'
    elif any(word in text_lower for word in ['hello', 'hi', 'hey', 'greetings']):
        return 'chitchat'

    return 'question'  # default


# ══════════════════════════════════════════════════════════════════════════════
#  2. CONTEXT BUILDER  — episodic + semantic memory retrieval
# ══════════════════════════════════════════════════════════════════════════════

def context_builder_handler(event: dict, context: Any) -> dict:
    """
    Retrieves:
      • Short-term (DynamoDB) — last N turns in session
      • Semantic (Bedrock KB RAG) — relevant knowledge chunks
    Returns enriched context dict consumed by reasoning_engine.
    """
    session_id = event["session_id"]
    user_input = event["user_input"]

    short_term = _get_short_term_memory(session_id, limit=10)
    semantic = _retrieve_from_kb(user_input, top_k=5)

    return {
        **event,
        "context": {
            "short_term_memory": short_term,
            "semantic_memory": semantic,
        },
    }


def _get_short_term_memory(session_id: str, limit: int = 10) -> list[dict]:
    """Fetch last `limit` turns from DynamoDB episodic memory."""
    try:
        resp = memory_table.query(
            KeyConditionExpression="session_id = :sid",
            ExpressionAttributeValues={":sid": session_id},
            ScanIndexForward=False,
            Limit=limit,
        )
        items = resp.get("Items", [])
        # Return in chronological order
        return list(reversed(items))
    except ClientError as e:
        print(f"[context_builder] DynamoDB error: {e}")
        return []


def _retrieve_from_kb(query: str, top_k: int = 5) -> list[dict]:
    """RAG retrieval from Bedrock Knowledge Base (OpenSearch Serverless)."""
    try:
        resp = bedrock_agent.retrieve(
            knowledgeBaseId=KB_ID,
            retrievalQuery={"text": query},
            retrievalConfiguration={
                "vectorSearchConfiguration": {"numberOfResults": top_k}
            },
        )
        return [
            {
                "content": r["content"]["text"],
                "score": r.get("score", 0.0),
                "source": r.get("location", {}).get("s3Location", {}).get("uri", ""),
            }
            for r in resp.get("retrievalResults", [])
        ]
    except ClientError as e:
        print(f"[context_builder] Bedrock KB error: {e}")
        return []


# ══════════════════════════════════════════════════════════════════════════════
#  3. REASONING ENGINE  — ReAct loop with Bedrock
# ══════════════════════════════════════════════════════════════════════════════

SYSTEM_PROMPT = """You are a self-learning AI assistant. You have access to:
1. Conversation history (short-term memory)
2. Relevant knowledge chunks retrieved from a knowledge base (semantic memory)
3. External tools you can call

Use the ReAct pattern: Thought → Action → Observation → ... → Final Answer.

When you learn something new or correct from this conversation, note it explicitly
as [LEARNING]: <what was learned> so the system can update its knowledge base.

Be precise, cite your sources from the semantic memory when relevant."""

TOOL_DEFINITIONS = [
    {
        "toolSpec": {
            "name": "web_search",
            "description": "Search the internet for up-to-date information.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "calculator",
            "description": "Evaluate a mathematical expression.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {"expression": {"type": "string"}},
                    "required": ["expression"],
                }
            },
        }
    },
]


def reasoning_engine_handler(event: dict, context: Any) -> dict:
    """
    Assembles the full prompt from context and calls Bedrock (Claude).
    Implements a tool-use loop (ReAct) — no fine-tuning, purely prompting.
    """
    session_id = event["session_id"]
    user_input = event["user_input"]
    ctx = event.get("context", {})

    messages = _build_messages(user_input, ctx)
    raw_response, learnings, tool_calls = _react_loop(messages)

    # Persist this turn to DynamoDB
    _save_turn(session_id, user_input, raw_response)

    return {
        **event,
        "raw_response": raw_response,
        "learnings": learnings,          # extracted [LEARNING]: tags
        "tool_calls_log": tool_calls,
    }


def _build_messages(user_input: str, ctx: dict) -> list[dict]:
    """Convert memory + current input into Bedrock Messages API format."""
    messages: list[dict] = []

    # Add short-term history as alternating user/assistant turns
    for turn in ctx.get("short_term_memory", []):
        messages.append({"role": "user", "content": [{"text": turn.get("user", "")}]})
        messages.append({"role": "assistant", "content": [{"text": turn.get("assistant", "")}]})

    # Inject semantic memory as a system-style user message
    semantic = ctx.get("semantic_memory", [])
    if semantic:
        chunks = "\n\n".join(
            f"[Source: {c['source']} | score: {c['score']:.2f}]\n{c['content']}"
            for c in semantic
        )
        messages.append(
            {
                "role": "user",
                "content": [{"text": f"<semantic_memory>\n{chunks}\n</semantic_memory>\n\n{user_input}"}],
            }
        )
    else:
        messages.append({"role": "user", "content": [{"text": user_input}]})

    return messages


def _react_loop(messages: list[dict], max_iterations: int = 5) -> tuple[str, list[str], list[dict]]:
    """
    ReAct loop: repeatedly calls Bedrock; if it requests a tool,
    executes it and feeds the result back.  Stops when the model
    issues a final text response or max_iterations is reached.
    """
    learnings: list[str] = []
    tool_calls_log: list[dict] = []

    for _ in range(max_iterations):
        response = bedrock_rt.converse(
            modelId=MODEL_ID,
            system=[{"text": SYSTEM_PROMPT}],
            messages=messages,
            toolConfig={"tools": TOOL_DEFINITIONS},
            inferenceConfig={"maxTokens": 2048, "temperature": 0.3},
        )

        stop_reason = response["stopReason"]
        output_message = response["output"]["message"]
        messages.append(output_message)

        if stop_reason == "end_turn":
            # Extract final text
            text = _extract_text(output_message)
            learnings = _extract_learnings(text)
            return text, learnings, tool_calls_log

        if stop_reason == "tool_use":
            tool_results = []
            for block in output_message["content"]:
                if block.get("type") != "toolUse":
                    continue
                tool_name = block["name"]
                tool_input = block["input"]
                tool_use_id = block["toolUseId"]

                result = _execute_tool(tool_name, tool_input)
                tool_calls_log.append(
                    {"tool": tool_name, "input": tool_input, "result": result}
                )
                tool_results.append(
                    {
                        "toolResult": {
                            "toolUseId": tool_use_id,
                            "content": [{"text": json.dumps(result)}],
                        }
                    }
                )

            messages.append({"role": "user", "content": tool_results})

    # Fallback: return whatever the last message contained
    last_text = _extract_text(messages[-1]) if messages else "No response generated."
    return last_text, learnings, tool_calls_log


def _execute_tool(name: str, tool_input: dict) -> Any:
    """Dispatch tool calls — extend with your own tools."""
    if name == "calculator":
        try:
            return {"result": eval(tool_input["expression"], {"__builtins__": {}})}
        except Exception as e:
            return {"error": str(e)}
    # web_search, database_lookup, etc. — add here
    return {"error": f"Tool '{name}' not implemented"}


def _extract_text(message: dict) -> str:
    content = message.get("content", [])
    print(f"[DEBUG] _extract_text content: {json.dumps(content)[:200]}")

    for block in content:
        if isinstance(block, str):
            return block
        if isinstance(block, dict):
            # Try both 'type' and direct 'text' key
            if block.get("type") == "text" or "text" in block:
                text_value = block.get("text", "")
                print(f"[DEBUG] Found text: {text_value[:100]}")
                return text_value
    print("[DEBUG] No text found in message")
    return ""


def _extract_learnings(text: str) -> list[str]:
    """Parse [LEARNING]: lines from model output."""
    return [
        line.split("[LEARNING]:", 1)[1].strip()
        for line in text.splitlines()
        if "[LEARNING]:" in line
    ]


def _save_turn(session_id: str, user: str, assistant: str) -> None:
    """Persist turn to DynamoDB with TTL for auto-expiry."""
    memory_table.put_item(
        Item={
            "session_id": session_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "user": user,
            "assistant": assistant,
            "ttl": int(time.time()) + CACHE_TTL,
        }
    )


# ══════════════════════════════════════════════════════════════════════════════
#  4. RESPONSE HANDLER  — confidence scoring & output
# ══════════════════════════════════════════════════════════════════════════════

def response_handler(event: dict, context: Any) -> dict:
    """
    Post-processes the raw response:
      • Strips [LEARNING]: markers from user-facing output
      • Computes a simple confidence score
      • Returns clean API response
    """
    raw = event.get("raw_response", "")
    clean = "\n".join(
        line for line in raw.splitlines() if not line.strip().startswith("[LEARNING]:")
    ).strip()

    confidence = _score_confidence(raw, event.get("context", {}))

    return {
        **event,
        "response": clean,
        "confidence": confidence,
        "has_learnings": bool(event.get("learnings")),
    }


def _score_confidence(response: str, ctx: dict) -> float:
    """
    Heuristic confidence: boosted by semantic memory hits and response length.
    Replace with a proper LLM-as-judge call for production.
    """
    base = 0.5
    semantic_hits = len(ctx.get("semantic_memory", []))
    length_bonus = min(len(response) / 2000, 0.2)
    retrieval_bonus = min(semantic_hits * 0.06, 0.3)
    return round(min(base + length_bonus + retrieval_bonus, 1.0), 3)


# ══════════════════════════════════════════════════════════════════════════════
#  5. EVALUATOR  — RLHF-style feedback scoring
# ══════════════════════════════════════════════════════════════════════════════

def evaluator_handler(event: dict, context: Any) -> dict:
    """
    Scores agent response quality using Bedrock as a judge.
    Triggered by: (a) human thumbs-up/down, or (b) automated post-run.
    """
    body = _parse_body(event)
    session_id = body["session_id"]
    response_text = body["response"]
    user_query = body["user_query"]
    human_score = body.get("human_score")  # optional: 1 (good) / -1 (bad) / None

    auto_score = _llm_judge(user_query, response_text)
    final_score = human_score if human_score is not None else auto_score

    # Write score back to DynamoDB
    memory_table.update_item(
        Key={"session_id": session_id, "timestamp": body["timestamp"]},
        UpdateExpression="SET quality_score = :s, evaluated_at = :t",
        ExpressionAttributeValues={
            ":s": str(final_score),
            ":t": datetime.now(timezone.utc).isoformat(),
        },
    )

    return _ok({"session_id": session_id, "score": final_score, "auto_score": auto_score})


def _llm_judge(query: str, response: str) -> float:
    """Use Bedrock as an LLM judge — zero-shot, no fine-tuning."""
    prompt = f"""Rate the following AI assistant response on a scale from 0.0 to 1.0.

Criteria: accuracy, relevance, helpfulness, conciseness.

User query: {query}
AI response: {response}

Reply with ONLY a decimal number between 0.0 and 1.0. Nothing else."""

    text = _invoke_bedrock(prompt, max_tokens=5)
    try:
        return round(float(text.strip()), 3)
    except ValueError:
        return 0.5


# ══════════════════════════════════════════════════════════════════════════════
#  6. KNOWLEDGE UPDATER  — writes learnings back to KB + S3
# ══════════════════════════════════════════════════════════════════════════════

def knowledge_updater_handler(event: dict, context: Any) -> dict:
    """
    Closes the learning loop by:
      1. Writing learnings as new documents to S3 (Bedrock KB source)
      2. Triggering KB sync (StartIngestionJob)
      3. Archiving full interaction to S3 long-term store
    """
    learnings: list[str] = event.get("learnings", [])
    session_id = event["session_id"]
    response_text = event.get("raw_response", "")

    # Archive full interaction to S3
    _archive_interaction(session_id, event)

    # If there are learnings, add them to the KB
    if learnings:
        _ingest_learnings(session_id, learnings)

    return {**event, "knowledge_updated": bool(learnings), "learnings_count": len(learnings)}


def _archive_interaction(session_id: str, event: dict) -> None:
    """Write full interaction JSON to S3 for audit and long-term memory."""
    key = f"interactions/{session_id}/{datetime.now(timezone.utc).strftime('%Y/%m/%d/%H%M%S')}.json"
    s3.put_object(
        Bucket=HISTORY_BUCKET,
        Key=key,
        Body=json.dumps(event, default=str),
        ContentType="application/json",
    )


def _ingest_learnings(session_id: str, learnings: list[str]) -> None:
    """
    Writes new knowledge as a Markdown doc to the S3 source bucket
    and triggers a Bedrock KB ingestion job.
    """
    kb_bucket = os.environ["KB_SOURCE_BUCKET"]
    doc_key = f"learnings/{session_id}/{uuid.uuid4()}.md"
    doc_body = f"# Agent Learnings — Session {session_id}\n\n"
    doc_body += "\n".join(f"- {l}" for l in learnings)

    s3.put_object(
        Bucket=kb_bucket,
        Key=doc_key,
        Body=doc_body.encode(),
        ContentType="text/markdown",
    )

    # Start async KB ingestion job (Bedrock will embed & index)
    bedrock_agent_mgmt = boto3.client("bedrock-agent", region_name=AWS_REGION)
    try:
        bedrock_agent_mgmt.start_ingestion_job(
            knowledgeBaseId=KB_ID,
            dataSourceId=os.environ["KB_DATA_SOURCE_ID"],
        )
    except ClientError as e:
        print(f"[knowledge_updater] Ingestion job error: {e}")


# ══════════════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════════════

def _invoke_bedrock(prompt: str, max_tokens: int = 512) -> str:
    """Simple single-turn Bedrock invoke helper."""
    resp = bedrock_rt.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0.0},
    )
    return _extract_text(resp["output"]["message"])


def _parse_body(event: dict) -> dict:
    """Parse Lambda event body (API Gateway or direct invoke)."""
    if "body" in event:
        return json.loads(event["body"]) if isinstance(event["body"], str) else event["body"]
    return event


def _ok(data: dict, status: int = 200) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(data),
    }
