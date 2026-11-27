import { SUGGESTIONS, getRepoDisplay } from '../utils/chatUtils';
import { useChatSession } from '../hooks/useChatSession';
import { ChatHeader, MessageItem } from './chat/ChatDisplay';
import { TypingIndicator, ChatInput, SuggestionPills } from './chat/ChatInteraction';

export interface ChatInterfaceProps {
  repoUrl?: string;
  branch?: string;
  onBack?: () => void;
}

export default function ChatInterface({
  repoUrl = 'https://github.com/facebook/react',
  branch = 'HEAD',
  onBack,
}: ChatInterfaceProps) {
  const repoDisplay = getRepoDisplay(repoUrl);
  const {
    messages,
    inputQuery,
    setInputQuery,
    isTyping,
    copiedId,
    messagesEndRef,
    inputRef,
    sendMessage,
    copyMessage,
    clearChat,
  } = useChatSession(repoDisplay);

  return (
    <div className="chat-gradient-bg relative flex h-screen w-full flex-col overflow-hidden font-sans text-white">
      <ChatHeader
        repoDisplay={repoDisplay}
        onBack={onBack}
        showNewChat={messages.length > 1}
        onNewChat={clearChat}
      />

      <main className="relative z-10 flex-1 overflow-y-auto px-6 sm:px-10 lg:px-16 py-6">
        <div className="mx-auto flex w-full max-w-5xl lg:max-w-6xl flex-col gap-6">
          {messages.map((msg) => (
            <MessageItem
              key={msg.id}
              message={msg}
              repoUrl={repoUrl}
              branch={branch}
              isCopied={copiedId === msg.id}
              onCopy={copyMessage}
            />
          ))}

          {isTyping && <TypingIndicator />}

          <div ref={messagesEndRef} />
        </div>
      </main>

      <footer className="relative z-20 shrink-0 border-t border-border/40 bg-[#0C0F1A]/85 px-6 sm:px-10 py-3.5 backdrop-blur-xl">
        <div className="mx-auto w-full max-w-3xl flex flex-col items-center">
          <ChatInput
            inputRef={inputRef}
            query={inputQuery}
            setQuery={setInputQuery}
            onSend={sendMessage}
            isTyping={isTyping}
          />

          <SuggestionPills
            suggestions={SUGGESTIONS}
            onSelect={sendMessage}
          />

          <p className="mt-2 text-center text-[10px] text-muted">
            CodeAtlas indexes GitHub repositories to provide contextual answers with exact source-code citations.
          </p>
        </div>
      </footer>
    </div>
  );
}
