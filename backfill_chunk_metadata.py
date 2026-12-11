from backend.rag import document_collection
from backend.chunk_metadata import extract_chunk_metadata
from time import perf_counter


def backfill_chunk_metadata():

    start = perf_counter()

    results = document_collection.get(
        include=["documents", "metadatas"]
    )

    total_chunks = len(results["ids"])

    print("TOTAL CHUNKS:", total_chunks)

    updated_ids = []
    updated_metadatas = []

    unchanged_count = 0

    for chunk_id, document, metadata in zip(
        results["ids"],
        results["documents"],
        results["metadatas"]
    ):

        structural_metadata = extract_chunk_metadata(
            document
        )

        new_metadata = {
            **metadata,
            **structural_metadata
        }

        if new_metadata == metadata:
            unchanged_count += 1
            continue

        updated_ids.append(chunk_id)
        updated_metadatas.append(new_metadata)

    # Update metadata in batches.
    batch_size = 100

    for index in range(
        0,
        len(updated_ids),
        batch_size
    ):

        document_collection.update(
            ids=updated_ids[index:index + batch_size],
            metadatas=updated_metadatas[
                index:index + batch_size
            ]
        )

        print(
            "UPDATED:",
            min(index + batch_size, len(updated_ids)),
            "/",
            len(updated_ids)
        )

    elapsed = perf_counter() - start

    print("\nBACKFILL SUMMARY")
    print("-" * 50)
    print("Total chunks:", total_chunks)
    print("Updated chunks:", len(updated_ids))
    print("Unchanged chunks:", unchanged_count)
    print(f"Execution time: {elapsed:.3f}s")


if __name__ == "__main__":
    backfill_chunk_metadata()