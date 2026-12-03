import React from 'react';

interface MarkdownTextProps {
  text: string;
  className?: string;
}

function renderInline(line: string): React.ReactNode[] {
  const parts: React.ReactNode[] = [];
  const regex = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  while ((match = regex.exec(line)) !== null) {
    if (match.index > lastIndex) {
      parts.push(line.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith('**') && token.endsWith('**')) {
      parts.push(
        <strong key={key++} className="font-semibold text-zinc-50">
          {token.slice(2, -2)}
        </strong>
      );
    } else if (token.startsWith('`') && token.endsWith('`')) {
      parts.push(
        <code
          key={key++}
          className="rounded bg-zinc-800/90 px-1.5 py-0.5 text-[12px] font-mono text-emerald-300"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith('*') && token.endsWith('*')) {
      parts.push(
        <em key={key++} className="italic text-zinc-200">
          {token.slice(1, -1)}
        </em>
      );
    }
    lastIndex = regex.lastIndex;
  }

  if (lastIndex < line.length) {
    parts.push(line.slice(lastIndex));
  }
  return parts;
}

export const MarkdownText: React.FC<MarkdownTextProps> = ({ text, className = '' }) => {
  if (!text) return null;
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  const blocks: React.ReactNode[] = [];
  let listItems: React.ReactNode[] = [];
  let listType: 'ul' | 'ol' | null = null;
  let blockKey = 0;

  const flushList = () => {
    if (listItems.length === 0) return;
    if (listType === 'ol') {
      blocks.push(
        <ol key={blockKey++} className="my-2 ml-4 list-decimal space-y-1 text-sm leading-relaxed text-zinc-200">
          {listItems}
        </ol>
      );
    } else {
      blocks.push(
        <ul key={blockKey++} className="my-2 ml-4 list-disc space-y-1 text-sm leading-relaxed text-zinc-200 marker:text-emerald-400">
          {listItems}
        </ul>
      );
    }
    listItems = [];
    listType = null;
  };

  for (let i = 0; i < lines.length; i++) {
    const raw = lines[i];
    const trimmed = raw.trim();

    if (!trimmed) {
      flushList();
      continue;
    }

    if (trimmed.startsWith('### ')) {
      flushList();
      blocks.push(
        <h4 key={blockKey++} className="mt-3 mb-1 text-sm font-bold text-emerald-300">
          {renderInline(trimmed.slice(4))}
        </h4>
      );
      continue;
    }

    if (trimmed.startsWith('## ')) {
      flushList();
      blocks.push(
        <h3 key={blockKey++} className="mt-3 mb-1.5 text-[15px] font-bold text-zinc-50">
          {renderInline(trimmed.slice(3))}
        </h3>
      );
      continue;
    }

    if (trimmed.startsWith('# ')) {
      flushList();
      blocks.push(
        <h2 key={blockKey++} className="mt-3 mb-1.5 text-base font-bold text-zinc-50">
          {renderInline(trimmed.slice(2))}
        </h2>
      );
      continue;
    }

    const ulMatch = /^[-*•]\s+(.*)$/.exec(trimmed);
    if (ulMatch) {
      if (listType === 'ol') flushList();
      listType = 'ul';
      listItems.push(<li key={i}>{renderInline(ulMatch[1])}</li>);
      continue;
    }

    const olMatch = /^\d+[.)]\s+(.*)$/.exec(trimmed);
    if (olMatch) {
      if (listType === 'ul') flushList();
      listType = 'ol';
      listItems.push(<li key={i}>{renderInline(olMatch[1])}</li>);
      continue;
    }

    flushList();
    blocks.push(
      <p key={blockKey++} className="my-1.5 text-sm leading-relaxed text-zinc-200">
        {renderInline(trimmed)}
      </p>
    );
  }
  flushList();

  return <div className={`space-y-0.5 ${className}`}>{blocks}</div>;
};
