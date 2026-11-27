import { useEffect, useRef, useState } from 'react';
import { streamChatMessage } from '../api/chat';
import {
  type Message,
  appendMessageContent,
  createMessage,
  createWelcomeMessage,
  parseInlineCitations,
} from '../utils/chatUtils';

export function useChatSession(repoDisplay: string) {
  const [messages, setMessages] = useState<Message[]>(() => [
    createWelcomeMessage(repoDisplay),
  ]);
  const [inputQuery, setInputQuery] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const sendMessage = async (textToSend?: string) => {
    const query = (textToSend ?? inputQuery).trim();
    if (!query || isTyping) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    const userMessage = createMessage('user', query, `user-${Date.now()}`);
    setMessages((prev) => [...prev, userMessage]);
    setInputQuery('');
    setIsTyping(true);

    const assistantId = `assistant-${Date.now()}`;
    let messageAdded = false;

    try {
      const fullText = await streamChatMessage(
        { query, repo_id: repoDisplay },
        (token) => {
          if (!messageAdded) {
            messageAdded = true;
            setIsTyping(false);
            setMessages((prev) => [
              ...prev,
              createMessage('assistant', token, assistantId),
            ]);
          } else {
            setMessages((prev) => appendMessageContent(prev, assistantId, token));
          }
        },
        controller.signal
      );

      if (!messageAdded) {
        setMessages((prev) => [
          ...prev,
          createMessage('assistant', 'No response generated.', assistantId),
        ]);
      } else {
        const citations = parseInlineCitations(fullText);
        if (citations.length > 0) {
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantId ? { ...msg, citations } : msg
            )
          );
        }
      }
    } catch (err) {
      if (controller.signal.aborted) return;

      const errorText =
        err instanceof Error
          ? err.message
          : 'Unable to reach the backend API. Please try again.';

      setMessages((prev) =>
        messageAdded
          ? appendMessageContent(prev, assistantId, `\n\n${errorText}`)
          : [...prev, createMessage('assistant', errorText, assistantId)]
      );
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setIsTyping(false);
    }
  };

  const copyMessage = (id: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const clearChat = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsTyping(false);
    setMessages([createWelcomeMessage(repoDisplay, `welcome-${Date.now()}`)]);
  };

  return {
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
  };
}
