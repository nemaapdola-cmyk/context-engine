"""Example: AI Agent integration with Context Engine API."""

import asyncio
import httpx


async def interact_with_context_engine():
    """Example showing how an AI agent can use the Context Engine API."""

    base_url = "http://localhost:8000"

    async with httpx.AsyncClient() as client:
        # 1. Health check
        print("🏥 Checking API health...")
        response = await client.get(f"{base_url}/health")
        print(f"Status: {response.json()['status']}\n")

        # 2. Index a repository
        print("📚 Indexing repository...")
        index_request = {
            "repo_path": "/path/to/your/repository",
            "languages": ["python", "javascript"],
            "incremental": False,
        }

        response = await client.post(f"{base_url}/index", json=index_request)
        result = response.json()
        repo_id = result["repo_id"]
        print(f"✅ Indexed: {result['files_indexed']} files")
        print(f"   Repo ID: {repo_id}\n")

        # 3. Query for code context
        print("🔍 Querying for authentication code...")
        query_request = {
            "query": "Find all authentication and user login functions",
            "repo_id": repo_id,
            "limit": 10,
            "include_dependencies": True,
        }

        response = await client.post(f"{base_url}/query", json=query_request)
        result = response.json()

        print(f"✅ Found {len(result['contexts'])} relevant snippets:")
        print(f"   - Total files: {result['total_files']}")
        print(f"   - Languages: {', '.join(result['languages_used'])}")
        print(f"   - Total tokens: {result['total_tokens']}\n")

        # 4. Show results
        for i, ctx in enumerate(result["contexts"][:3], 1):
            print(f"Result {i}:")
            print(f"  File: {ctx['file_path']}")
            print(f"  Symbol: {ctx['symbol_kind']} {ctx['symbol_name']}")
            print(f"  Score: {ctx['score']:.3f}")
            print(f"  Lines: {ctx['start_line']}-{ctx['end_line']}")
            print()

        # 5. Get formatted context for LLM
        print("📄 Formatted context for LLM prompt:")
        print(result["formatted_context"][:500] + "...\n")

        # 6. Get repository stats
        print("📊 Repository statistics...")
        response = await client.get(f"{base_url}/stats/{repo_id}")
        stats = response.json()
        print(f"Vector store: {stats['vector_store']}\n")


if __name__ == "__main__":
    asyncio.run(interact_with_context_engine())
