export type ActionState =
  | "ready_to_assess"
  | "awaiting_user_answer"
  | "passed"
  | "passed_awaiting_next"
  | "topic_mastered"
  | "failed_needs_tutor"
  | "tutored";

export interface AgentState {
  user_id: string;
  target_topic_id: string;
  assessing_topic_id: string | null;
  user_message: string | null;
  messages: string[];
  action: ActionState;
  // --- NEW: Context Tracking ---
  current_question?: string;
  evaluation_feedback?: string;
}

export interface AccessRequest {
  user_id: string;
  target_topic_id: string;
  user_message?: string;
  assessing_topic_id?: string | null;
  current_question?: string;
  evaluation_feedback?: string;
  messages?: string[];
  current_action?: string; // <-- NEW
}

export interface TopicNode {
  id: string;
  name: string;
  type: "Chapter" | "Section";
  parent_id?: string;
  mastery_score: number;
}

export interface PrerequisiteEdge {
  source: string;
  target: string;
}