// Knowledge Graph Learner - Sample Schema + Seed Data
// Run in Neo4j Browser or via cypher-shell.

CREATE CONSTRAINT topic_id_unique IF NOT EXISTS
FOR (t:Topic)
REQUIRE t.id IS UNIQUE;

CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.id IS UNIQUE;

MERGE (t1:Topic {id: "intro_python", name: "Intro to Python", content: "Variables, types, and control flow."})
MERGE (t2:Topic {id: "functions", name: "Functions", content: "Defining and using functions."})
MERGE (t3:Topic {id: "oop", name: "Object-Oriented Programming", content: "Classes, objects, inheritance."})
MERGE (t4:Topic {id: "graphs", name: "Graph Fundamentals", content: "Nodes, edges, traversals."})
MERGE (t5:Topic {id: "agentic_rag", name: "Agentic RAG", content: "Retrieval + agents + memory loops."});

// Means left topic is required before right topic.
MERGE (t1)-[:PREREQUISITE_FOR]->(t2)
MERGE (t2)-[:PREREQUISITE_FOR]->(t3)
MERGE (t1)-[:PREREQUISITE_FOR]->(t4)
MERGE (t3)-[:PREREQUISITE_FOR]->(t5)
MERGE (t4)-[:PREREQUISITE_FOR]->(t5);

MERGE (u1:User {id: "user_001", name: "Asha"})
MERGE (u2:User {id: "user_002", name: "Kai"});

MERGE (u1)-[m1:HAS_MASTERY]->(t1)
SET m1.score = 0.95, m1.attempts = 3
MERGE (u1)-[m2:HAS_MASTERY]->(t2)
SET m2.score = 0.82, m2.attempts = 4
MERGE (u1)-[m3:HAS_MASTERY]->(t3)
SET m3.score = 0.61, m3.attempts = 5
MERGE (u1)-[m4:HAS_MASTERY]->(t4)
SET m4.score = 0.78, m4.attempts = 2

MERGE (u2)-[k1:HAS_MASTERY]->(t1)
SET k1.score = 0.88, k1.attempts = 2
MERGE (u2)-[k2:HAS_MASTERY]->(t2)
SET k2.score = 0.55, k2.attempts = 6;
