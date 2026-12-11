from backend.rag import document_collection


conversation_ids = [23, 24, 25]


for conversation_id in conversation_ids:

    print("\n" + "=" * 60)
    print("CONVERSATION:", conversation_id)
    print("=" * 60)

    results = document_collection.get(
        where={"conversation_id": conversation_id},
        include=["documents", "metadatas"]
    )

    print("TOTAL CHUNKS:", len(results["ids"]))

    for chunk_id, document, metadata in zip(
        results["ids"],
        results["documents"],
        results["metadatas"]
    ):

        print("\nCHUNK ID:", chunk_id)
        print("METADATA:", metadata)
        print("FIRST LINE:", repr(document.splitlines()[0])
              if document.splitlines() else "")
        print("-" * 60)


print("\nMetadata inspection completed.")