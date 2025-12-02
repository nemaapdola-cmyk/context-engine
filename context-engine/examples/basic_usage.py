"""Example: Using Context Engine with AI Agent."""

import asyncio
from pathlib import Path

from src.core.engine import ContextEngine


async def main():
    """Example usage of Context Engine."""

    # Initialize engine
    print("🚀 Initializing Context Engine...")
    engine = ContextEngine()

    # Index a repository
    print("\n📚 Indexing repository...")
    repo_path = Path("./example_repo")  # Replace with your repo path
    
    try:
        repo_id = await engine.index_repository(
            repo_path=repo_path,
            languages=["python", "javascript"],  # Optional: filter languages
        )
        print(f"✅ Repository indexed successfully! ID: {repo_id}")
    except Exception as e:
        print(f"❌ Indexing failed: {e}")
        return

    # Query for relevant code
    print("\n🔍 Querying for authentication code...")
    queries = [
        "Find authentication and login functions",
        "Show database connection setup",
        "Where is error handling implemented?",
        "Find all API endpoints",
    ]

    for query in queries:
        print(f"\n📝 Query: {query}")
        
        try:
            context = await engine.query(
                query=query,
                repo_id=repo_id,
                limit=5,
            )

            print(f"✅ Found {len(context.contexts)} relevant code snippets:")
            print(f"   - Total files: {context.total_files}")
            print(f"   - Languages: {', '.join(context.languages_used)}")
            print(f"   - Total tokens: {context.total_tokens}")

            # Show first result
            if context.contexts:
                first = context.contexts[0]
                print(f"\n   Top result:")
                print(f"   File: {first.file_path}")
                print(f"   Symbol: {first.symbol_kind} {first.symbol_name}")
                print(f"   Score: {first.score:.3f}")
                print(f"   Lines: {first.start_line}-{first.end_line}")

        except Exception as e:
            print(f"❌ Query failed: {e}")

    # Format context for LLM
    print("\n📄 Formatted context for LLM:")
    formatted = engine.context_assembler.format_for_prompt(context)
    print(formatted[:500] + "...\n")  # Show first 500 chars

    # Clean up
    engine.close()
    print("✅ Engine closed successfully!")


if __name__ == "__main__":
    asyncio.run(main())
