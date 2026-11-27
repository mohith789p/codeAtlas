import React from 'react';
import {
  Send,
  Bot,
} from 'lucide-react';
import { type SuggestionItem } from '../../utils/chatUtils';

// ---------------------------------------------------------------------------
// 1. Typing Indicator Component
// ---------------------------------------------------------------------------
export function TypingIndicator() {
  return (
    <div className="flex items-center gap-3">
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-border bg-surface text-primary">
        <Bot size={20} />
      </div>
      <div className="flex items-center gap-1.5 rounded-2xl border border-border bg-surface px-4 py-2.5 text-secondary shadow-sm">
        <div className="h-2 w-2 animate-bounce rounded-full bg-primary [animation-delay:-0.3s]" />
        <div className="h-2 w-2 animate-bounce rounded-full bg-primary [animation-delay:-0.15s]" />
        <div className="h-2 w-2 animate-bounce rounded-full bg-primary" />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2. Centered Compact Input Form
// ---------------------------------------------------------------------------
interface ChatInputProps {
  inputRef: React.RefObject<HTMLInputElement | null>;
  query: string;
  setQuery: (val: string) => void;
  onSend: () => void;
  isTyping: boolean;
}

export function ChatInput({
  inputRef,
  query,
  setQuery,
  onSend,
  isTyping,
}: ChatInputProps) {
  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    onSend();
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="flex items-center gap-2.5 w-full rounded-xl border border-[#2B3145]/80 bg-[#161822]/95 px-3 py-2 shadow-xl backdrop-blur-xl focus-within:border-primary/80 focus-within:ring-1 focus-within:ring-primary/80"
    >
      <input
        ref={inputRef}
        type="text"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Ask anything about this repository..."
        className="flex-1 min-w-0 bg-transparent px-2 py-0.5 text-sm sm:text-base text-white placeholder-muted outline-none"
      />

      <button
        type="submit"
        disabled={!query.trim() || isTyping}
        title="Send message"
        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#2563eb] text-white shadow-md transition-all hover:bg-blue-600 active:scale-95 disabled:cursor-not-allowed disabled:opacity-40"
      >
        <Send size={16} strokeWidth={2.5} />
      </button>
    </form>
  );
}

// ---------------------------------------------------------------------------
// 3. Suggestion Pills Row Component
// ---------------------------------------------------------------------------
interface SuggestionPillsProps {
  suggestions: SuggestionItem[];
  onSelect: (prompt: string) => void;
}

export function SuggestionPills({ suggestions, onSelect }: SuggestionPillsProps) {
  return (
    <div className="mt-2.5 flex flex-wrap items-center justify-center gap-2 w-full">
      {suggestions.map((item, idx) => {
        const Icon = item.icon;
        return (
          <button
            key={idx}
            onClick={() => onSelect(item.prompt)}
            className="flex items-center gap-1.5 rounded-full border border-[#2B3145]/70 bg-[#161822]/80 px-3 py-1.5 text-xs font-medium text-secondary backdrop-blur-md transition-all duration-150 hover:bg-[rgba(59,130,246,0.12)] hover:border-[rgba(59,130,246,0.4)] hover:text-white active:scale-95 cursor-pointer"
          >
            <Icon size={14} className="shrink-0" />
            <span>{item.label}</span>
          </button>
        );
      })}
    </div>
  );
}
