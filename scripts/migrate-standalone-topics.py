import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hotspot_v2.persistence import V2Repository
from hotspot_v2.topics import STANDALONE_METHOD, propose_intelligence_topics


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Split legacy clustered topic relationships into standalone topics."
    )
    parser.add_argument("--db", default="var/hotspot-v2.db")
    args = parser.parse_args()

    repository = V2Repository(args.db)
    before = Counter(
        relationship.topic_id
        for relationship in repository.list_topic_relationships()
    )
    changed = propose_intelligence_topics(repository)
    relationships = repository.list_topic_relationships()
    after = Counter(relationship.topic_id for relationship in relationships)

    print(f"before_clustered_topics={sum(count > 1 for count in before.values())}")
    print(f"migrated_relationships={len(changed)}")
    print(f"after_clustered_topics={sum(count > 1 for count in after.values())}")
    print(f"signals={len(repository.list_candidate_signals())}")
    print(f"relationships={len(relationships)}")
    print(
        "unique_relationship_topics="
        f"{len({relationship.topic_id for relationship in relationships})}"
    )
    print(
        "non_standalone_relationships="
        f"{sum(relationship.method != STANDALONE_METHOD for relationship in relationships)}"
    )


if __name__ == "__main__":
    main()
