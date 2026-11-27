import {
  ArrowLeft,
  Bot,
  User,
  Sparkles,
  FileCode,
  Copy,
  Check,
  RotateCcw,
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  type Message,
  buildGithubCitationUrl,
  linkifyInlineCitations,
} from '../../utils/chatUtils';

// ---------------------------------------------------------------------------
// 1. Chat Header Component
// ---------------------------------------------------------------------------
interface ChatHeaderProps {
  repoDisplay: string;
  onBack?: () => void;
  showNewChat: boolean;
  onNewChat: () => void;
}

export function ChatHeader({
  repoDisplay,
  onBack,
  showNewChat,
  onNewChat,
}: ChatHeaderProps) {
  return (
    <header className="relative z-20 flex min-h-[72px] shrink-0 items-center justify-between border-b border-border/40 px-6 sm:px-10 lg:px-16 py-3">
      <div className="flex items-center gap-4">
        {onBack && (
          <button
            onClick={onBack}
            title="Change repository"
            className="flex h-10 w-10 items-center justify-center rounded-xl border border-border/60 bg-surface/40 text-secondary backdrop-blur-md transition-colors hover:border-primary hover:text-white"
          >
            <ArrowLeft size={20} />
          </button>
        )}

        {/* CodeAtlas Title with Repo in Sub-section */}
        <div className="flex flex-col">
          <h1 className="text-2xl sm:text-3xl font-black tracking-tight text-white leading-none">
            Code<span className="text-primary">Atlas</span>
          </h1>
          <div className="mt-1 flex items-center gap-1.5 text-xs sm:text-sm text-secondary">
            <FileCode size={14} className="text-primary shrink-0" />
            <span className="font-mono text-slate-300 font-medium tracking-wide">{repoDisplay}</span>
          </div>
        </div>
      </div>

      {/* Right Header Action */}
      <div className="flex items-center gap-3">
        {showNewChat && (
          <button
            onClick={onNewChat}
            title="Reset conversation"
            className="flex items-center gap-1.5 rounded-full border border-border/60 bg-surface/40 px-4 py-2 text-xs font-semibold text-secondary backdrop-blur-md transition-colors hover:border-primary hover:text-white"
          >
            <RotateCcw size={14} />
            <span>New Chat</span>
          </button>
        )}
      </div>
    </header>
  );
}

// ---------------------------------------------------------------------------
// 2. Message Item (User or Assistant Bubble)
// ---------------------------------------------------------------------------
interface MessageItemProps {
  message: Message;
  repoUrl?: string;
  branch?: string;
  isCopied: boolean;
  onCopy: (id: string, text: string) => void;
}

export function MessageItem({
  message,
  repoUrl,
  branch = 'HEAD',
  isCopied,
  onCopy,
}: MessageItemProps) {
  const isUser = message.sender === 'user';
  const renderedContent =
    !isUser && repoUrl
      ? linkifyInlineCitations(message.content, repoUrl, branch)
      : message.content;

  return (
    <div className={`flex gap-3 sm:gap-4 ${isUser ? 'justify-end' : 'justify-start'}`}>
      {/* Bot Avatar */}
      {!isUser && (
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-border bg-surface text-primary shadow-sm">
          <Bot size={20} />
        </div>
      )}

      {/* Message Bubble - 70% to 80% maximum width */}
      <div
        className={`group relative rounded-2xl p-4 sm:p-5 text-sm sm:text-base leading-relaxed ${
          isUser
            ? 'max-w-[70%] sm:max-w-[75%] border border-primary/30 bg-primary/15 text-white shadow-lg'
            : 'max-w-[75%] sm:max-w-[80%] border border-[#2B3145]/70 bg-[#161822]/90 text-slate-200 shadow-xl backdrop-blur-md'
        }`}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <div className="space-y-3 break-words">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                h1: ({ children }) => (
                  <h1 className="text-lg sm:text-xl font-bold text-white mt-3 first:mt-0">
                    {children}
                  </h1>
                ),
                h2: ({ children }) => (
                  <h2 className="text-base sm:text-lg font-bold text-white mt-3 first:mt-0">
                    {children}
                  </h2>
                ),
                h3: ({ children }) => (
                  <h3 className="text-sm sm:text-base font-semibold text-white mt-2.5 first:mt-0">
                    {children}
                  </h3>
                ),
                p: ({ children }) => <p className="leading-relaxed">{children}</p>,
                ul: ({ children }) => (
                  <ul className="list-disc pl-5 space-y-1.5">{children}</ul>
                ),
                ol: ({ children }) => (
                  <ol className="list-decimal pl-5 space-y-1.5">{children}</ol>
                ),
                li: ({ children }) => <li className="leading-relaxed">{children}</li>,
                hr: () => <hr className="border-border/60 my-3" />,
                blockquote: ({ children }) => (
                  <blockquote className="border-l-2 border-primary/60 pl-3 text-secondary italic">
                    {children}
                  </blockquote>
                ),
                a: ({ href, children }) => (
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 rounded px-1 py-0.5 text-primary underline decoration-primary/40 underline-offset-2 hover:text-blue-300 hover:decoration-primary"
                  >
                    {children}
                  </a>
                ),
                code: ({ className, children, ...props }) => {
                  const isBlock = Boolean(className?.includes('language-'));
                  if (isBlock) {
                    return (
                      <code className="font-mono text-xs sm:text-sm text-slate-100" {...props}>
                        {children}
                      </code>
                    );
                  }
                  return (
                    <code
                      className="rounded bg-background/80 px-1.5 py-0.5 font-mono text-xs sm:text-sm text-blue-300 border border-border/50"
                      {...props}
                    >
                      {children}
                    </code>
                  );
                },
                pre: ({ children }) => (
                  <pre className="overflow-x-auto rounded-xl border border-border bg-background/90 p-3.5 text-xs sm:text-sm leading-relaxed">
                    {children}
                  </pre>
                ),
              }}
            >
              {renderedContent}
            </ReactMarkdown>
          </div>
        )}

        {/* Source Code Citations */}
        {message.citations && message.citations.length > 0 && (
          <div className="mt-4 border-t border-border/70 pt-3">
            <p className="mb-2 text-xs font-semibold text-secondary flex items-center gap-1.5">
              <Sparkles size={13} className="text-primary" />
              Source Code Citations:
            </p>
            <div className="flex flex-wrap gap-2">
              {message.citations.map((cite, index) => {
                const pillContent = (
                  <>
                    <FileCode size={13} />
                    <code>{cite.file}</code>
                    <span className="text-muted">{cite.lines}</span>
                  </>
                );
                const pillClass =
                  'inline-flex items-center gap-1.5 rounded-md border border-border bg-background/80 px-2.5 py-1 text-xs text-primary transition-colors hover:border-primary/60 hover:bg-primary/10';

                return repoUrl ? (
                  <a
                    key={index}
                    href={buildGithubCitationUrl(repoUrl, cite.file, cite.lines, branch)}
                    target="_blank"
                    rel="noopener noreferrer"
                    title={`Open ${cite.file} (${cite.lines}) on GitHub`}
                    className={pillClass}
                  >
                    {pillContent}
                  </a>
                ) : (
                  <span key={index} className={pillClass}>
                    {pillContent}
                  </span>
                );
              })}
            </div>
          </div>
        )}

        <div className="mt-2.5 flex items-center justify-between gap-4 text-xs text-muted">
          <span>{message.timestamp}</span>
          <button
            onClick={() => onCopy(message.id, message.content)}
            title={isUser ? 'Copy message' : 'Copy response'}
            className="opacity-0 transition-opacity group-hover:opacity-100 text-secondary hover:text-white"
          >
            {isCopied ? (
              <Check size={14} className="text-emerald-400" />
            ) : (
              <Copy size={14} />
            )}
          </button>
        </div>
      </div>

      {/* User Avatar */}
      {isUser && (
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-primary/40 bg-primary/20 text-primary shadow-sm">
          <User size={20} />
        </div>
      )}
    </div>
  );
}