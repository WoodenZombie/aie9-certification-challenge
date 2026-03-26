import { useEffect, useMemo, useState } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  Edge,
  Handle,
  Node,
  NodeMouseHandler,
  NodeProps,
  PanOnScrollMode,
  Position,
} from "@xyflow/react";
import type { PrerequisiteEdge, TopicNode } from "../types";

// --- CUSTOM NODES (Unchanged) ---
interface SectionNodeData extends Record<string, unknown> {
  label: string;
  mastery: number;
  isActive: boolean;
}

interface ChapterNodeData extends Record<string, unknown> {
  name: string;
}

type SectionNode = Node<SectionNodeData, "section">;
type ChapterNode = Node<ChapterNodeData, "chapter">;

const CHAPTER_WIDTH = 240;
const CHAPTER_HEIGHT = 40;

const SectionNode = ({ data }: NodeProps<SectionNode>) => {
  const masteryClass = data.mastery >= 0.8 ? "bg-emerald-500/20" : "bg-rose-500/20";
  const ringClass = data.isActive
    ? "ring-2 ring-sky-400 animate-pulse"
    : "ring-1 border-slate-700";

  return (
    <div
      className={`min-w-[160px] rounded-lg border border-slate-700 px-4 py-3 text-sm text-slate-100 ${masteryClass} ${ringClass}`}
    >
      <div className="font-semibold">{data.label}</div>
      <div className="mt-1 text-xs text-slate-300">
        Mastery: {(data.mastery * 100).toFixed(0)}%
      </div>
    </div>
  );
};

const ChapterNode = ({ data }: NodeProps<ChapterNode>) => (
  <div className="text-center p-4">
    <h2 className="text-2xl font-bold tracking-wide text-slate-200">{data.name}</h2>
    <Handle type="target" position={Position.Top} className="opacity-0" />
    <Handle type="source" position={Position.Bottom} className="opacity-0" />
  </div>
);

// --- LAYOUT ENGINE (Updated to return maxY) ---
const getVerticalLayout = (nodes: Node[], edges: Edge[]) => {
  const centerX = 400;
  let currentY = 0;

  const CHAPTER_WIDTH = 240; 
  const SECTION_WIDTH = 200; 

  const outNodes = nodes.map((node, index) => {
    if (node.type === "chapter") {
      const chapterName = (node.data.name as string) || "";
      const estimatedLines = Math.ceil(chapterName.length / 14);
      const extraHeight = Math.max(0, (estimatedLines - 1) * 40); 
      
      const newNode = {
        ...node,
        position: { x: centerX - (CHAPTER_WIDTH / 2), y: currentY },
      };
      
      currentY += 120 + extraHeight; 
      return newNode;
    }

    const isEven = index % 2 === 0;
    const staggerOffset = isEven ? -30 : 30; 

    const newNode = {
      ...node,
      position: { 
        x: centerX - (SECTION_WIDTH / 2) + staggerOffset, 
        y: currentY 
      },
    };
    currentY += 110; 
    return newNode;
  });

  const outEdges = edges.map((e) => ({
    ...e,
    type: "smoothstep",
  }));

  // NEW: Return the total height of the graph so we can lock the scrolling bounds
  return { nodes: outNodes, edges: outEdges, maxY: currentY };
};

// --- MAIN COMPONENT ---
interface KnowledgeGraphProps {
  topics: TopicNode[];
  edges: PrerequisiteEdge[];
  assessingTopicId: string | null;
  onSectionClick: (topicId: string) => void;
}

const KnowledgeGraph = ({
  topics,
  edges: prerequisiteEdges,
  assessingTopicId,
  onSectionClick,
}: KnowledgeGraphProps) => {
  const [layoutedNodes, setLayoutedNodes] = useState<Node[]>([]);
  const [layoutedEdges, setLayoutedEdges] = useState<Edge[]>([]);
  const [graphHeight, setGraphHeight] = useState(1000); // Track height for constraints

  const nodeTypes = useMemo(
    () => ({
      chapter: ChapterNode,
      section: SectionNode,
    }),
    []
  );

  const handleNodeClick: NodeMouseHandler = (_, node) => {
    if (node.type === "section") {
      onSectionClick(node.id);
    }
  };

  useEffect(() => {
    if (!topics.length) return;

    const getSortWeight = (id: string) => {
      const parts = id.split('_').slice(1).map(num => parseInt(num, 10) || 0);
      const p1 = parts[0] || 0;
      const p2 = parts[1] || 0;
      const p3 = parts[2] || 0;
      return p1 * 10000 + p2 * 100 + p3;
    };

    const sortedTopics = [...topics].sort((a, b) => getSortWeight(a.id) - getSortWeight(b.id));

    const baseNodes: Node[] = sortedTopics.map((topic) => {
      if (topic.type === "Chapter") {
        return {
          id: topic.id,
          type: "chapter",
          position: { x: 0, y: 0 },
          data: { name: topic.name },
          style: { width: CHAPTER_WIDTH, height: CHAPTER_HEIGHT },
        };
      }

      return {
        id: topic.id,
        type: "section",
        position: { x: 0, y: 0 },
        data: {
          label: topic.name,
          mastery: topic.mastery_score,
          isActive: assessingTopicId === topic.id,
        },
        sourcePosition: Position.Bottom,
        targetPosition: Position.Top,
      };
    });

    const baseEdges: Edge[] = prerequisiteEdges.map((edge) => ({
      id: `${edge.source}-${edge.target}`,
      source: edge.source,
      target: edge.target,
      animated: true,
      style: { stroke: "#38bdf8" },
      type: "smoothstep",
    }));

    const { nodes, edges, maxY } = getVerticalLayout(baseNodes, baseEdges);
    setLayoutedNodes(nodes);
    setLayoutedEdges(edges);
    setGraphHeight(maxY); // Save the calculated height
  }, [assessingTopicId, prerequisiteEdges, topics]);

  return (
    <div className="h-full w-full">
      <ReactFlow
        nodes={layoutedNodes}
        edges={layoutedEdges}
        nodeTypes={nodeTypes}
        onNodeClick={handleNodeClick}
        
        // --- FIX IS HERE ---
        // 1. Removed fitView and fitViewOptions completely.
        // 2. Added initialViewport to start at the top, perfectly zoomed in.
        // 3. Added minZoom and maxZoom explicitly.
        defaultViewport={{ x: 50, y: 50, zoom: 0.95 }}
        minZoom={0.5}
        maxZoom={1.5}
        
        zoomOnScroll={false}
        zoomOnPinch={false}
        zoomOnDoubleClick={false}
        nodesDraggable={false} 
        panOnDrag={false} 
        panOnScroll={true}
        panOnScrollMode={PanOnScrollMode.Vertical}
        translateExtent={[
          [Number.NEGATIVE_INFINITY, -50], 
          [Number.POSITIVE_INFINITY, graphHeight + 200] 
        ]}
      >
        <Background gap={24} color="#1e293b" />
        <Controls showZoom={false} showInteractive={false} />
      </ReactFlow>
    </div>
  );
};

export default KnowledgeGraph;