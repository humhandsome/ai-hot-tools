from hotspot_v2.persistence import TopicRelationship, V2Repository


STANDALONE_METHOD = "standalone_signal"
STANDALONE_REASON = (
    "每条采集信息使用独立主题，当前系统已停用聚类。"
)


def propose_intelligence_topics(
    repository: V2Repository,
    *,
    embedding_provider: object | None = None,
    similarity_threshold: float = 0.45,
) -> list[TopicRelationship]:
    del embedding_provider, similarity_threshold
    changed_relationships: list[TopicRelationship] = []
    relationships = repository.list_topic_relationships()
    relationships_by_topic: dict[int, list[TopicRelationship]] = {}
    for relationship in relationships:
        relationships_by_topic.setdefault(relationship.topic_id, []).append(relationship)

    existing_by_signal: dict[int, TopicRelationship] = {}
    for topic_relationships in relationships_by_topic.values():
        ordered = sorted(
            topic_relationships,
            key=lambda relationship: relationship.relationship_id,
        )
        for index, relationship in enumerate(ordered):
            signal = repository.get_candidate_signal(relationship.signal_id)
            target_topic_id = relationship.topic_id
            if index > 0:
                target_topic_id = repository.create_intelligence_topic(signal.title).topic_id
            if (
                target_topic_id != relationship.topic_id
                or relationship.method != STANDALONE_METHOD
                or relationship.review_status != "seeded"
            ):
                relationship = repository.assign_topic_relationship(
                    relationship.relationship_id,
                    topic_id=target_topic_id,
                    method=STANDALONE_METHOD,
                    reason=STANDALONE_REASON,
                    score=1.0,
                    threshold=1.0,
                    review_status="seeded",
                )
                changed_relationships.append(relationship)
            existing_by_signal[relationship.signal_id] = relationship

    for signal in repository.list_candidate_signals():
        if signal.signal_id in existing_by_signal:
            continue
        topic = repository.create_intelligence_topic(signal.title)
        relationship = repository.propose_topic_relationship(
            topic_id=topic.topic_id,
            signal_id=signal.signal_id,
            method=STANDALONE_METHOD,
            reason=STANDALONE_REASON,
            score=1.0,
            threshold=1.0,
            review_status="seeded",
        )
        existing_by_signal[signal.signal_id] = relationship
        changed_relationships.append(relationship)

    return changed_relationships
