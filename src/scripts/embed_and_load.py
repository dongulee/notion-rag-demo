"""
embed_and_load.py - Load chunked documents into Weaviate with text2vec-openai vectorization.

Usage:
    python embed_and_load.py [--input PATH] [--collection NAME] [--recreate]
"""

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv
import os

import weaviate
import weaviate.classes.config as wc
from weaviate.auth import Auth
from weaviate.classes.init import AdditionalConfig, Timeout

load_dotenv()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Embed and load chunks into Weaviate.")
    parser.add_argument(
        "--input",
        default="data/chunks/chunks.json",
        help="Path to the input chunks JSON file (default: data/chunks/chunks.json)",
    )
    parser.add_argument(
        "--collection",
        default="NotionDocument",
        help="Weaviate collection name (default: NotionDocument)",
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="Delete and recreate the collection if it already exists",
    )
    return parser.parse_args()


def get_env_var(name: str, required: bool = True) -> str | None:
    value = os.getenv(name)
    if required and not value:
        raise EnvironmentError(f"Required environment variable '{name}' is not set.")
    return value


def build_client() -> weaviate.WeaviateClient:
    import urllib.parse

    url = get_env_var("WEAVIATE_URL")
    api_key = get_env_var("WEAVIATE_API_KEY", required=False)
    grpc_url = get_env_var("WEAVIATE_GRPC_URL", required=False)

    parsed = urllib.parse.urlparse(url)
    http_host = parsed.hostname
    http_port = parsed.port or (443 if parsed.scheme == "https" else 80)
    http_secure = parsed.scheme == "https"

    grpc_host = http_host
    grpc_port = 443 if http_secure else 50051
    grpc_secure = http_secure

    if grpc_url:
        grpc_parsed = urllib.parse.urlparse(grpc_url)
        grpc_host = grpc_parsed.hostname or grpc_host
        grpc_port = grpc_parsed.port or grpc_port
        grpc_secure = grpc_parsed.scheme == "https" or grpc_secure

    connect_kwargs = dict(
        http_host=http_host,
        http_port=http_port,
        http_secure=http_secure,
        grpc_host=grpc_host,
        grpc_port=grpc_port,
        grpc_secure=grpc_secure,
    )
    if api_key:
        connect_kwargs["auth_credentials"] = Auth.api_key(api_key)

    return weaviate.connect_to_custom(
        **connect_kwargs,
        skip_init_checks=True,
        additional_config=AdditionalConfig(timeout=Timeout(init=30, query=60, insert=180)),
    )


def ensure_collection(client: weaviate.WeaviateClient, collection_name: str, recreate: bool) -> None:
    exists = client.collections.exists(collection_name)

    if exists and recreate:
        client.collections.delete(collection_name)
        exists = False

    if not exists:
        client.collections.create(
            name=collection_name,
            properties=[
                wc.Property(name="content", data_type=wc.DataType.TEXT),
                wc.Property(name="title", data_type=wc.DataType.TEXT),
                wc.Property(name="section", data_type=wc.DataType.TEXT),
                wc.Property(name="source_url", data_type=wc.DataType.TEXT),
                wc.Property(name="date", data_type=wc.DataType.TEXT),
                wc.Property(name="chunk_index", data_type=wc.DataType.INT),
            ],
            vectorizer_config=wc.Configure.Vectorizer.text2vec_transformers(),
            reranker_config=wc.Configure.Reranker.transformers(),
        )


def load_chunks(input_path: str) -> list[dict]:
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Input JSON must be a list of chunk objects.")
    return data


def insert_chunks(client: weaviate.WeaviateClient, collection_name: str, chunks: list[dict]) -> int:
    collection = client.collections.get(collection_name)

    objects = [
        {
            "content": chunk.get("content", ""),
            "title": chunk.get("title", ""),
            "section": chunk.get("section", ""),
            "source_url": chunk.get("source_url", ""),
            "date": chunk.get("date", ""),
            "chunk_index": chunk.get("chunk_index", 0),
        }
        for chunk in chunks
    ]

    response = collection.data.insert_many(objects)

    if response.has_errors:
        errors = [str(e) for e in response.errors.values()]
        raise RuntimeError(f"Batch insert encountered errors: {errors}")

    return len(objects)


def verify_count(client: weaviate.WeaviateClient, collection_name: str) -> int:
    collection = client.collections.get(collection_name)
    result = collection.aggregate.over_all(total_count=True)
    return result.total_count


def main() -> None:
    args = parse_args()
    client = None

    try:
        client = build_client()
    except Exception as exc:
        print(json.dumps({"error": f"Connection failed: {exc}"}), file=sys.stderr)
        sys.exit(1)

    try:
        chunks = load_chunks(args.input)
        ensure_collection(client, args.collection, args.recreate)
        loaded = insert_chunks(client, args.collection, chunks)
        verified = verify_count(client, args.collection)

        print(json.dumps({
            "collection": args.collection,
            "loaded": loaded,
            "verified_count": verified,
        }))

    except Exception as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        sys.exit(1)

    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    main()
