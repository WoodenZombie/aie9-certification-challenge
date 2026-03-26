import { useEffect, useRef } from "react";

import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkMath from "remark-math";
import "katex/dist/katex.min.css";

interface ChatInterfaceProps {
  messages: string[];
  isLoading: boolean;
  canSend: boolean;
  draft: string;
  onDraftChange: (value: string) => void;
  onSendMessage: (message: string) => void;
}

/**
 * Renders the chat conversation and input composer with markdown and math support.
 * @param props.messages - Ordered list of chat messages to display.
 * @param props.isLoading - Whether a reply is currently being generated.
 * @param props.canSend - Whether the user is allowed to send a message.
 * @param props.draft - The current draft message.
 * @param props.onDraftChange - Callback when the draft text changes.
 * @param props.onSendMessage - Callback to send a message.
 */
function ChatInterface({
  messages,
  isLoading,
  canSend,
  draft,
  onDraftChange,
  onSendMessage,
}: ChatInterfaceProps): JSX.Element {
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    // Auto-scroll follows new messages without forcing focus changes.
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isLoading]);

  useEffect(() => {
    if (!inputRef.current) return;
    // Clamp the composer height to six lines while retaining scroll access.
    const computedStyles = window.getComputedStyle(inputRef.current);
    const lineHeight = Number.parseFloat(computedStyles.lineHeight || "0");
    const paddingTop = Number.parseFloat(computedStyles.paddingTop || "0");
    const paddingBottom = Number.parseFloat(computedStyles.paddingBottom || "0");
    const maxHeight = lineHeight * 6 + paddingTop + paddingBottom;

    inputRef.current.style.height = "0px";
    const nextHeight = Math.min(inputRef.current.scrollHeight, maxHeight);
    inputRef.current.style.height = `${nextHeight}px`;
  }, [draft]);

  return (
    <>
      <div className="flex-1 space-y-4 overflow-y-auto px-6 py-6 scrollbar-hidden">
        {messages.map((message, index) => {
          const isUser = message.startsWith("You:");
          const isSystem = message.startsWith("System:");

          if (isSystem) {
            return (
              <div key={index} className="flex justify-center my-4">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 bg-slate-900 px-3 py-1 rounded-full border border-slate-800 text-center">
                  {message.replace("System: ", "")}
                </span>
              </div>
            );
          }

          return (
            <div
              key={`${message}-${index}`}
              className={`rounded-xl px-5 py-3.5 text-sm text-slate-200 shadow-sm transition-all ${
                isUser
                  ? "bg-sky-600/20 ml-12 border border-sky-500/30 text-sky-50"
                  : "bg-slate-800 mr-12 border border-slate-700/50 leading-relaxed"
              }`}
            >
              <div className="prose prose-invert max-w-none">
                <ReactMarkdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>
                  {isUser ? message.replace("You: ", "") : message}
                </ReactMarkdown>
              </div>
            </div>
          );
        })}
        {isLoading && (
          <div className="rounded-xl border border-slate-700/50 bg-slate-800/80 px-5 py-3.5 text-sm text-slate-400 mr-12 animate-pulse flex items-center gap-2">
            <div
              className="h-2 w-2 bg-sky-500 rounded-full animate-bounce"
              style={{ animationDelay: "0ms" }}
            ></div>
            <div
              className="h-2 w-2 bg-sky-500 rounded-full animate-bounce"
              style={{ animationDelay: "150ms" }}
            ></div>
            <div
              className="h-2 w-2 bg-sky-500 rounded-full animate-bounce"
              style={{ animationDelay: "300ms" }}
            ></div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="border-t border-slate-800 px-6 py-5 bg-slate-950">
        <div className="flex gap-3">
          <textarea
            ref={inputRef}
            rows={1}
            placeholder={canSend ? "Type your answer..." : "Waiting for the next topic..."}
            className="flex-1 resize-none rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500 disabled:cursor-not-allowed disabled:opacity-50 transition-colors shadow-inner scrollbar-hidden overflow-y-auto"
            value={draft}
            onChange={(event) => onDraftChange(event.target.value)}
            disabled={!canSend || isLoading}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                onSendMessage(draft);
              }
            }}
          />
          <button
            type="button"
            onClick={() => onSendMessage(draft)}
            disabled={!canSend || isLoading}
            className="rounded-lg bg-sky-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-sky-500 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-500 shadow-sm"
          >
            Send
          </button>
        </div>
      </div>
    </>
  );
}

export default ChatInterface;