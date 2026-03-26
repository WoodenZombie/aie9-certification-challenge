from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from neo4j import GraphDatabase
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()

MASTERY_THRESHOLD = 0.8


class PrerequisiteCheck(BaseModel):
    """Represents a prerequisite mastery requirement.

    Args:
        topic_id (str): Identifier for the prerequisite topic.
        topic_name (str): Display name for the topic.
        score (float): Mastery score for the topic.
        attempts (int): Number of attempts for the topic.

    Returns:
        None: Pydantic model instance representing a prerequisite check.
    """

    topic_id: str
    topic_name: str
    score: float
    attempts: int


class AccessResult(BaseModel):
    """Result object for prerequisite access checks.

    Args:
        status (str): Pass or Fail status.
        user_id (str): Identifier for the learner.
        target_topic_id (str): Requested topic identifier.
        missing_prerequisites (List[PrerequisiteCheck]): Missing topics.
        weakest_prerequisite_topic_id (Optional[str]): Weakest prerequisite id.
        weakest_prerequisite_topic_name (Optional[str]): Weakest prerequisite name.
        message (str): User facing message.
        current_mastery (float): Mastery score for target topic.

    Returns:
        None: Pydantic model instance representing access check results.
    """

    status: str
    user_id: str
    target_topic_id: str
    missing_prerequisites: List[PrerequisiteCheck] = Field(default_factory=list)
    weakest_prerequisite_topic_id: Optional[str] = None
    weakest_prerequisite_topic_name: Optional[str] = None
    message: str
    current_mastery: float = 0.0


class Neo4jClient:
    """Neo4j client with helper methods for mastery and content retrieval.

    Args:
        None: Configuration is read from environment variables.

    Returns:
        None: Initializes a client instance for database access.
    """

    def __init__(self) -> None:
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = os.getenv("NEO4J_USER", "neo4j")
        self.password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
        self.embedding_model = os.getenv(
            "OPENAI_EMBEDDING_MODEL",
            "text-embedding-3-small",
        )
        self.openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    def close(self) -> None:
        """Close the underlying Neo4j driver.

        Args:
            None: This method does not accept arguments.

        Returns:
            None: Closes the driver connection.
        """

        self.driver.close()

    def get_topic_prerequisites(self, target_topic_id: str) -> List[Dict[str, Any]]:
        """Fetch prerequisite topics ordered from deepest to shallowest.

        Args:
            target_topic_id (str): Topic identifier to check.

        Returns:
            List[Dict[str, Any]]: List of prerequisite rows with depth metadata.
        """

        query = """
        MATCH path = (pre:Topic)-[:PREREQUISITE_FOR*1..10]->(target:Topic {id: $target_topic_id})
        WITH pre, min(length(path)) as depth
        RETURN pre.id AS topic_id, pre.name AS topic_name, depth
        ORDER BY depth DESC
        """
        with self.driver.session() as session:
            rows = session.run(query, target_topic_id=target_topic_id)
            return [dict(row) for row in rows]

    def get_user_mastery_map(
        self,
        user_id: str,
        topic_ids: List[str],
    ) -> Dict[str, Tuple[float, int]]:
        """Return mastery scores and attempts for a set of topics.

        Args:
            user_id (str): Learner identifier.
            topic_ids (List[str]): Topic identifiers to query.

        Returns:
            Dict[str, Tuple[float, int]]: Mapping of topic id to (score, attempts).
        """

        if not topic_ids:
            return {}

        query = """
        MATCH (u:User {id: $user_id})-[m:HAS_MASTERY]->(t:Topic)
        WHERE t.id IN $topic_ids
        RETURN t.id AS topic_id, coalesce(m.score, 0.0) AS score, coalesce(m.attempts, 0) AS attempts
        """
        with self.driver.session() as session:
            rows = session.run(query, user_id=user_id, topic_ids=topic_ids)
            return {
                row["topic_id"]: (float(row["score"]), int(row["attempts"]))
                for row in rows
            }

    def update_user_mastery(self, user_id: str, topic_id: str, delta: float) -> None:
        """Update mastery by a delta and clamp the final score.

        Args:
            user_id (str): Learner identifier.
            topic_id (str): Topic identifier to update.
            delta (float): Score delta to apply.

        Returns:
            None: Applies the update to the database.
        """

        query = """
        MERGE (u:User {id: $user_id})
        WITH u
        MATCH (t:Topic {id: $topic_id})
        MERGE (u)-[m:HAS_MASTERY]->(t)
        SET m.attempts = coalesce(m.attempts, 0) + 1,
            m.score = CASE
                WHEN coalesce(m.score, 0.0) + $delta > 1.0 THEN 1.0
                WHEN coalesce(m.score, 0.0) + $delta < 0.0 THEN 0.0
                ELSE coalesce(m.score, 0.0) + $delta
            END
        """
        with self.driver.session() as session:
            session.run(query, user_id=user_id, topic_id=topic_id, delta=delta)

    def check_access(self, user_id: str, target_topic_id: str) -> AccessResult:
        """Validate prerequisites and return access details.

        Args:
            user_id (str): Learner identifier.
            target_topic_id (str): Requested topic identifier.

        Returns:
            AccessResult: Details about access status and missing prerequisites.
        """

        prerequisites = self.get_topic_prerequisites(target_topic_id)

        target_mastery_data = self.get_user_mastery_map(user_id, [target_topic_id])
        current_target_score = target_mastery_data.get(target_topic_id, (0.0, 0))[0]

        if not prerequisites:
            return AccessResult(
                status="Pass",
                user_id=user_id,
                target_topic_id=target_topic_id,
                current_mastery=current_target_score,
                message="No prerequisites. Mastery verified.",
            )

        prerequisite_ids = [prereq["topic_id"] for prereq in prerequisites]
        mastery_map = self.get_user_mastery_map(
            user_id=user_id,
            topic_ids=prerequisite_ids,
        )

        missing: List[PrerequisiteCheck] = []
        weakest: Optional[PrerequisiteCheck] = None

        for prereq in prerequisites:
            score, attempts = mastery_map.get(prereq["topic_id"], (0.0, 0))
            if score < MASTERY_THRESHOLD:
                check = PrerequisiteCheck(
                    topic_id=prereq["topic_id"],
                    topic_name=prereq["topic_name"],
                    score=score,
                    attempts=attempts,
                )
                missing.append(check)
                if weakest is None:
                    # Keep the earliest gap to guide the next learning target.
                    weakest = check

        if not missing:
            return AccessResult(
                status="Pass",
                user_id=user_id,
                target_topic_id=target_topic_id,
                current_mastery=current_target_score,
                message="Mastery verified.",
            )

        fail_message = (
            "Access Denied: We need to build your foundation first. "
            f"You haven't mastered {weakest.topic_name} yet."
        )

        return AccessResult(
            status="Fail",
            user_id=user_id,
            target_topic_id=target_topic_id,
            missing_prerequisites=missing,
            weakest_prerequisite_topic_id=weakest.topic_id,
            weakest_prerequisite_topic_name=weakest.topic_name,
            current_mastery=current_target_score,
            message=fail_message,
        )

    def get_knowledge_graph(
        self,
        user_id: str,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Fetch the topic graph and user mastery data.

        Args:
            user_id (str): Learner identifier for mastery lookup.

        Returns:
            Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]: Graph nodes and edges.
        """

        topic_query = """
        MATCH (t:Topic)
        OPTIONAL MATCH (t)-[:PART_OF]->(parent:Topic)
        OPTIONAL MATCH (u:User {id: $user_id})-[m:HAS_MASTERY]->(t)
        RETURN t.id AS id,
               t.name AS name,
               coalesce(t.type, 'Section') AS type,
               parent.id AS parent_id,
               coalesce(m.score, 0.0) AS mastery_score
        ORDER BY t.name
        """

        edge_query = """
        MATCH (pre:Topic)-[:PREREQUISITE_FOR]->(post:Topic)
        RETURN pre.id AS source, post.id AS target
        ORDER BY pre.id, post.id
        """

        with self.driver.session() as session:
            nodes = [dict(row) for row in session.run(topic_query, user_id=user_id)]
            edges = [dict(row) for row in session.run(edge_query)]

        return nodes, edges

    def create_vector_index(self) -> None:
        """Create the vector index if it does not already exist.

        Args:
            None: This method does not accept arguments.

        Returns:
            None: Ensures the index exists in the database.
        """

        query = """
        CREATE VECTOR INDEX chunk_embedding_index IF NOT EXISTS
        FOR (c:Chunk) ON (c.embedding)
        OPTIONS {indexConfig: {
            `vector.dimensions`: 1536,
            `vector.similarity_function`: 'cosine'
        }}
        """
        with self.driver.session() as session:
            session.run(query)

    def vector_search_by_topic(
        self,
        *,
        topic_id: str,
        query_text: str,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Retrieve vector matches filtered to a single topic.

        Args:
            topic_id (str): Topic identifier to filter by.
            query_text (str): Query to embed and search against.
            top_k (int): Maximum number of results to return.

        Returns:
            List[Dict[str, Any]]: Ranked list of chunk matches.
        """

        embedding_resp = self.openai_client.embeddings.create(
            model=self.embedding_model,
            input=query_text,
        )
        query_embedding = embedding_resp.data[0].embedding

        # Over-fetch candidates to avoid filtering out relevant chunks by topic.
        query = """
        CALL db.index.vector.queryNodes('chunk_embedding_index', 100, $query_embedding)
        YIELD node, score
        MATCH (node)-[:ABOUT_TOPIC]->(t:Topic)
        WHERE t.id = $topic_id
        RETURN node.id AS chunk_id,
            node.content AS content,
            coalesce(node.page, 0) AS page,
            coalesce(node.section, 'Unknown section') AS section,
            score
        ORDER BY score DESC
        LIMIT $top_k
        """
        with self.driver.session() as session:
            rows = session.run(
                query,
                top_k=top_k,
                query_embedding=query_embedding,
                topic_id=topic_id,
            )
            return [dict(row) for row in rows]

    def get_full_topic_content(self, topic_id: str) -> str:
        """Retrieve all content for a topic without vector search.

        Args:
            topic_id (str): Topic identifier.

        Returns:
            str: Concatenated topic content ordered by page and id.
        """

        query = """
        MATCH (c:Chunk)-[:ABOUT_TOPIC]->(t:Topic {id: $topic_id})
        RETURN c.content AS content
        ORDER BY c.page ASC, c.id ASC
        """
        with self.driver.session() as session:
            rows = session.run(query, topic_id=topic_id)
            return "\n\n".join([row["content"] for row in rows])


_db_client: Optional[Neo4jClient] = None


def get_db_client() -> Neo4jClient:
    """Return a shared Neo4j client instance.

    Args:
        None: This function does not accept arguments.

    Returns:
        Neo4jClient: Singleton client instance.
    """

    global _db_client
    if _db_client is None:
        _db_client = Neo4jClient()
    return _db_client