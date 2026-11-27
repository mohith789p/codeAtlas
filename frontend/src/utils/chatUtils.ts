import { Code2, Zap, ShieldCheck, Terminal, FlaskConical, type LucideIcon } from 'lucide-react';

export interface Citation {
  file: string;
  lines: string;
}

export interface Message {
  id: string;
  sender: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  timestamp: string;
}

export interface SuggestionItem {
  label: string;
  icon: LucideIcon;
  prompt: string;
}

export const SUGGESTIONS: SuggestionItem[] = [
  { label: 'Architecture', icon: Code2, prompt: 'Explain the project architecture and module boundaries' },
  { label: 'API Endpoints', icon: Zap, prompt: 'Where are the main API endpoints and routes defined?' },
  { label: 'Auth & Security', icon: ShieldCheck, prompt: 'How is authentication, authorization, and security handled?' },
  { label: 'Setup & Stack', icon: Terminal, prompt: 'What dependencies and setup steps are needed to build and run this?' },
  { label: 'Test Suite', icon: FlaskConical, prompt: 'How are tests structured and how do I run them?' },
];

export function getRepoDisplay(repoUrl: string): string {
  return repoUrl.replace(/^https?:\/\/github\.com\//, '');
}

export function formatTimestamp(): string {
  return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export function createWelcomeMessage(repoDisplay: string, id = 'welcome-1'): Message {
  return {
    id,
    sender: 'assistant',
    content: `Hey there! ${repoDisplay} is all indexed. Feel free to ask how anything works—every answer comes with direct source-code citations for easy verification.`,
    timestamp: 'Just now',
  };
}

export function createMessage(
  sender: Message['sender'],
  content: string,
  id = `${sender}-${Date.now()}`,
  citations?: Citation[]
): Message {
  return {
    id,
    sender,
    content,
    citations,
    timestamp: formatTimestamp(),
  };
}

export function appendMessageContent(
  messages: Message[],
  id: string,
  chunk: string
): Message[] {
  return messages.map((msg) =>
    msg.id === id ? { ...msg, content: msg.content + chunk } : msg
  );
}

const CITATION_REGEX =
  /`?\[([^:\]\r\n]+?):((?:L?\d+(?:\s*[-‑–—]\s*L?\d+)?)(?:\s*,\s*L?\d+(?:\s*[-‑–—]\s*L?\d+)?)*)\](?!\()`?/g;

const RANGE_REGEX = /L?(\d+)(?:\s*[-‑–—]\s*L?(\d+))?/g;

function normalizeLineRange(start: number, end: number): string {
  const low = Math.min(start, end);
  const high = Math.max(start, end);
  return low === high ? `L${low}` : `L${low}-L${high}`;
}

function parseLineRanges(rangesStr: string): Array<{ label: string; lines: string }> {
  const results: Array<{ label: string; lines: string }> = [];
  for (const match of rangesStr.matchAll(RANGE_REGEX)) {
    const start = match[1];
    const end = match[2];
    const lines = normalizeLineRange(Number(start), Number(end || start));
    const label = end ? `${start}-${end}` : start;
    results.push({ label, lines });
  }
  return results;
}

export function buildGithubCitationUrl(
  repoUrl: string,
  file: string,
  lines: string,
  branch = 'HEAD'
): string {
  const base = repoUrl.replace(/\/+$/, '');
  const cleanFile = file
    .replace(/\\/g, '/')
    .replace(/^\.?\//, '')
    .split('/')
    .map(encodeURIComponent)
    .join('/');
  const hash = lines.startsWith('L') ? lines : `L${lines}`;
  return `${base}/blob/${encodeURIComponent(branch)}/${cleanFile}#${hash}`;
}

export function linkifyInlineCitations(
  text: string,
  repoUrl: string,
  branch = 'HEAD'
): string {
  if (!text || !repoUrl) return text;

  const segments = text.split(/(```[\s\S]*?```)/g);
  return segments
    .map((segment, index) => {
      if (index % 2 === 1) return segment;
      return segment.replace(
        CITATION_REGEX,
        (_raw, file: string, rangesStr: string) => {
          const cleanFile = file.trim();
          const ranges = parseLineRanges(rangesStr);
          if (ranges.length === 0) return _raw;
          return ranges
            .map(({ label, lines }) => {
              const url = buildGithubCitationUrl(repoUrl, cleanFile, lines, branch);
              return `[${cleanFile}:${label}](${url})`;
            })
            .join(', ');
        }
      );
    })
    .join('');
}

export function parseInlineCitations(text: string): Citation[] {
  const seen = new Set<string>();
  const citations: Citation[] = [];

  for (const match of text.matchAll(CITATION_REGEX)) {
    const file = match[1].trim();
    for (const { lines } of parseLineRanges(match[2])) {
      const key = `${file}:${lines}`;
      if (!seen.has(key)) {
        seen.add(key);
        citations.push({ file, lines });
      }
    }
  }

  return citations;
}
