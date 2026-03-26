import { useCallback, useEffect, useMemo, useState } from "react";

import { fetchKnowledgeGraph, postAgentRoute } from "./api";
import ChatInterface from "./components/ChatInterface";
import KnowledgeGraph from "./components/KnowledgeGraph";
import type { AgentState, PrerequisiteEdge, TopicNode } from "./types";

const actionLabels: Record<string, string> = {
  ready_to_assess: "Ready to assess",
  awaiting_user_answer: "Awaiting your answer",
  passed: "Passed",
  passed_awaiting_next: "Correct - Ready for Next",
  topic_mastered: "Topic Mastered",
  failed_needs_tutor: "Needs tutoring",
  tutored: "Tutored",
};

/**
 * Top-level layout coordinating the knowledge graph and tutoring chat experience.
 */
function App(): JSX.Element {
  const [draft, setDraft] = useState<string>("");
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isGraphLoading, setIsGraphLoading] = useState<boolean>(true);
  const [graphNodes, setGraphNodes] = useState<TopicNode[]>([]);
  const [graphEdges, setGraphEdges] = useState<PrerequisiteEdge[]>([]);

  const [agentState, setAgentState] = useState<AgentState>({
    user_id: "user_001",
    target_topic_id: "sec_1_1",
    assessing_topic_id: "sec_1_1",
    user_message: null,
    messages: ["Welcome to Knowledge Graph Learner."],
    action: "ready_to_assess",
  });

  const loadGraph = useCallback(async (): Promise<void> => {
    try {
      const data = await fetchKnowledgeGraph();
      setGraphNodes(data.nodes);
      setGraphEdges(data.edges);
    } catch (error) {
      console.error("Failed to load knowledge graph", error);
    } finally {
      setIsGraphLoading(false);
    }
  }, []);

  useEffect(() => {
    // Fetch once on mount to avoid redundant graph requests on re-render.
    loadGraph();
  }, [loadGraph]);

  const canSend = [
    "awaiting_user_answer",
    "ready_to_assess",
    "tutored",
    "failed_needs_tutor",
    "passed_awaiting_next",
    "topic_mastered",
  ].includes(agentState.action);

  const statusText = useMemo<string>(() => {
    if (!agentState.assessing_topic_id) {
      return "No topic selected";
    }
    const topic = graphNodes.find((n) => n.id === agentState.assessing_topic_id);
    return `Assessing: ${topic ? topic.name : agentState.assessing_topic_id}`;
  }, [agentState.assessing_topic_id, graphNodes]);

  const handleSendMessage = useCallback(
    async (message: string): Promise<void> => {
      if (!message.trim() || !canSend || isLoading) return;

      const trimmed = message.trim();
      // Optimistically update the chat to keep the UI responsive during the request.
      const updatedMessages = [...agentState.messages, `You: ${trimmed}`];
      
      setAgentState((prev) => ({
        ...prev,
        user_message: trimmed,
        messages: updatedMessages,
      }));
      setDraft("");
      setIsLoading(true);

      try {
        const response = await postAgentRoute({
          user_id: agentState.user_id,
          target_topic_id: agentState.target_topic_id,
          assessing_topic_id: agentState.assessing_topic_id,
          user_message: trimmed,
          current_question: agentState.current_question,
          evaluation_feedback: agentState.evaluation_feedback,
          messages: updatedMessages,
          current_action: agentState.action,
        });

        setAgentState(response);
        await loadGraph();
      } catch (error) {
        console.error("Failed to send message", error);
        alert("We couldn't reach the tutor. Please try again.");
      } finally {
        setIsLoading(false);
      }
    },
    [agentState, canSend, isLoading, loadGraph]
  );

  const handleGraphSelection = useCallback(
    async (topicId: string): Promise<void> => {
      const targetNode = graphNodes.find((n) => n.id === topicId);
      const topicName = targetNode ? targetNode.name : topicId;
      const resetMessages = [`System: Switched target topic to ${topicName}`];
      
      setAgentState((prev) => ({
        ...prev,
        target_topic_id: topicId,
        assessing_topic_id: topicId,
        messages: resetMessages,
        current_question: undefined,
        evaluation_feedback: undefined,
      }));
      setIsLoading(true);

      try {
        const response = await postAgentRoute({
          user_id: agentState.user_id,
          target_topic_id: topicId,
          assessing_topic_id: topicId,
          user_message: undefined,
          current_question: undefined,
          evaluation_feedback: undefined,
          messages: resetMessages, 
          current_action: "ready_to_assess",
        });
        setAgentState(response);
        await loadGraph();
      } catch (error) {
        console.error("Failed to evaluate topic", error);
        alert("We couldn't update the topic. Please try again.");
      } finally {
        setIsLoading(false);
      }
    },
    [agentState.user_id, loadGraph, graphNodes]
  );

  return (
    <div className="flex h-full min-h-screen bg-slate-950 text-slate-100">
      <div className="flex w-3/5 flex-col border-r border-slate-800">
        <header className="border-b border-slate-800 px-6 py-4">
          <h1 className="text-lg font-semibold">Knowledge Map</h1>
          <p className="text-sm text-slate-400">Click a section to set the target topic.</p>
        </header>
        
        <div className="flex-1 relative">
          {isGraphLoading ? (
            <div className="flex h-full w-full items-center justify-center">
              <div className="flex flex-col items-center gap-4 text-slate-400">
                <div className="h-10 w-10 animate-spin rounded-full border-4 border-slate-800 border-t-sky-500"></div>
                <p className="font-medium tracking-wide">Loading Knowledge Map...</p>
              </div>
            </div>
          ) : (
            <KnowledgeGraph
              topics={graphNodes}
              edges={graphEdges}
              assessingTopicId={agentState.assessing_topic_id}
              onSectionClick={handleGraphSelection}
            />
          )}
        </div>
      </div>

      <div className="flex w-2/5 flex-col bg-slate-950">
        <header className="border-b border-slate-800 bg-slate-950 px-6 py-4 z-10">
          <div className="rounded-md border border-slate-800 bg-slate-900 px-4 py-2 text-sm font-medium text-slate-200 shadow-sm">
            {statusText}
          </div>
          <p className="mt-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
            Status: {actionLabels[agentState.action] ?? agentState.action}
          </p>
        </header>

        <ChatInterface
          messages={agentState.messages}
          isLoading={isLoading}
          canSend={canSend}
          draft={draft}
          onDraftChange={setDraft}
          onSendMessage={handleSendMessage}
        />
      </div>
    </div>
  );
}

export default App;