import argparse
import json
import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv
import weaviate
from weaviate.auth import AuthApiKey
from weaviate.classes.init import AdditionalConfig, Timeout
from weaviate.classes.query import MetadataQuery, Rerank

load_dotenv()


def main():
    parser = argparse.ArgumentParser(description="Search VoCDocument collection in Weaviate")
    parser.add_argument("--query", required=True, help="Search query text")
    parser.add_argument("--top-k", type=int, default=5, help="Number of results to return (default: 5)")
    args = parser.parse_args()

    weaviate_url = os.getenv("WEAVIATE_URL")
    weaviate_api_key = os.getenv("WEAVIATE_API_KEY")
    weaviate_grpc_url = os.getenv("WEAVIATE_GRPC_URL")

    if not weaviate_url:
        error = {
            "error": "weaviate_connection_failed",
            "message": "WEAVIATE_URL must be set in environment or .env file",
        }
        print(json.dumps(error, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)

    client = None
    try:
        import urllib.parse
        parsed = urllib.parse.urlparse(weaviate_url)
        http_host = parsed.hostname
        http_port = parsed.port or (443 if parsed.scheme == "https" else 80)
        http_secure = parsed.scheme == "https"
        grpc_host = http_host
        grpc_port = 443 if http_secure else 50051
        grpc_secure = http_secure
        if weaviate_grpc_url:
            gp = urllib.parse.urlparse(weaviate_grpc_url)
            grpc_host = gp.hostname or grpc_host
            grpc_port = gp.port or grpc_port
            grpc_secure = gp.scheme == "https" or grpc_secure

        connect_kwargs = dict(
            http_host=http_host,
            http_port=http_port,
            http_secure=http_secure,
            grpc_host=grpc_host,
            grpc_port=grpc_port,
            grpc_secure=grpc_secure,
        )
        if weaviate_api_key:
            connect_kwargs["auth_credentials"] = AuthApiKey(weaviate_api_key)

        client = weaviate.connect_to_custom(
            **connect_kwargs,
            skip_init_checks=True,
            additional_config=AdditionalConfig(timeout=Timeout(init=30, query=60, insert=180)),
        )

        collection = client.collections.get("NotionDocument")

        # Fetch more candidates, then rerank with cross-encoder
        fetch_limit = args.top_k * 3

        response = collection.query.near_text(
            query=args.query,
            limit=fetch_limit,
            rerank=Rerank(prop="content", query=args.query),
            return_metadata=MetadataQuery(distance=True, score=True),
        )

        results = []
        for obj in response.objects:
            props = obj.properties
            if obj.metadata and obj.metadata.rerank_score is not None:
                score = float(obj.metadata.rerank_score)
            else:
                distance = obj.metadata.distance if obj.metadata and obj.metadata.distance is not None else 0.0
                score = 1 - distance
            results.append(
                {
                    "content": props.get("content", ""),
                    "title": props.get("title", ""),
                    "section": props.get("section", ""),
                    "source_url": props.get("source_url", ""),
                    "score": score,
                }
            )

        results = sorted(results, key=lambda x: x["score"], reverse=True)[: args.top_k]

        output = {"query": args.query, "results": results}
        if not results:
            output["message"] = "검색 결과가 없습니다. 다른 키워드로 시도해 주세요."

        # Auto-save to .saige/last_search.json
        saige_dir = os.path.join(os.getcwd(), ".saige")
        os.makedirs(saige_dir, exist_ok=True)
        save_data = {
            "query": args.query,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "results": results,
        }
        with open(os.path.join(saige_dir, "last_search.json"), "w", encoding="utf-8") as f:
            json.dump(save_data, f, ensure_ascii=False, indent=2)

        print(json.dumps(output, ensure_ascii=False))

    except Exception as e:
        error = {
            "error": "weaviate_connection_failed",
            "message": str(e),
        }
        print(json.dumps(error, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    main()
