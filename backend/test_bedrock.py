import boto3, json, sys
sys.path.insert(0, ".")
from app.core.config import Settings
s = Settings()

client = boto3.client(
    "bedrock-runtime",
    region_name=s.aws_region,
    aws_access_key_id=s.aws_access_key_id,
    aws_secret_access_key=s.aws_secret_access_key
)

body = json.dumps({
    "anthropic_version": "bedrock-2023-05-31",
    "max_tokens": 20,
    "messages": [{"role": "user", "content": "say hi"}]
})

models_to_try = [
    "us.anthropic.claude-haiku-4-5-20251001-v1:0",
    "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    "us.anthropic.claude-sonnet-4-20250514-v1:0",
    "us.anthropic.claude-3-haiku-20240307-v1:0",
    "anthropic.claude-3-haiku-20240307-v1:0",
]

for model_id in models_to_try:
    try:
        resp = client.invoke_model(
            modelId=model_id,
            body=body,
            contentType="application/json",
            accept="application/json"
        )
        result = json.loads(resp["body"].read())
        print("SUCCESS:", model_id)
        print("  Response:", result["content"][0]["text"])
        break
    except Exception as e:
        err = str(e)[:100]
        print("FAILED: ", model_id)
        print("  Error:", err)
