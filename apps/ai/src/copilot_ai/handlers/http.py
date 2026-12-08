import json


def json_response(status: int, body: dict) -> dict:
    """รูปแบบ response ของ API Gateway HTTP API (payload v2)"""
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(body, ensure_ascii=False),
    }
