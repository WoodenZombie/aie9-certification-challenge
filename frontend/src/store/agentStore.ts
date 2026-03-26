import { create } from "zustand";
import type { StateCreator } from "zustand";
import type { AgentState, ActionState } from "../types";

interface AgentStore extends AgentState {
  setTargetTopicId: (topicId: string) => void;
  setAssessingTopicId: (topicId: string | null) => void;
  setAction: (action: ActionState) => void;
  addMessage: (message: string) => void;
  setUserMessage: (message: string | null) => void;
}

const initialState: AgentState = {
  user_id: "user_001",
  target_topic_id: "section_1",
  assessing_topic_id: "section_1",
  user_message: null,
  messages: ["Welcome to Knowledge Graph Learner."],
  action: "ready_to_assess",
};

const storeCreator: StateCreator<AgentStore> = (set) => ({
  ...initialState,
  setTargetTopicId: (topicId: string) =>
    set(() => ({
      target_topic_id: topicId,
      assessing_topic_id: topicId,
      action: "awaiting_user_answer",
    })),
  setAssessingTopicId: (topicId: string | null) =>
    set(() => ({ assessing_topic_id: topicId })),
  setAction: (action: ActionState) => set(() => ({ action })),
  addMessage: (message: string) =>
    set((state) => ({ messages: [...state.messages, message] })),
  setUserMessage: (message: string | null) => set(() => ({ user_message: message })),
});

export const useAgentStore = create<AgentStore>(storeCreator);
