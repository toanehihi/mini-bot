import { useEffect, useRef, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import ReactMarkdown from 'react-markdown';
import {
  ArrowUp, ArrowUpRight, BookOpen, Check, ChevronRight,
  Copy, FileText, Link2, LoaderCircle, MessageSquare, Plus, ShieldCheck,
  Sparkles, Play,
} from 'lucide-react';
import { askAssistant, safeHttpUrl } from './api';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  sources: string[];
  error?: boolean;
}

const SUGGESTIONS = [
  { icon: Play, title: 'Add a YouTube video', question: 'How do I add a YouTube video?' },
  { icon: BookOpen, title: 'Build a playlist', question: 'How do I create a playlist and assign it to a screen?' },
  { icon: FileText, title: 'Schedule my content', question: 'How do I schedule content to play at a specific time?' },
];

function BotMark({ small = false }: { small?: boolean }) {
  return <span className={`bot-mark${small ? ' bot-mark-small' : ''}`} aria-hidden="true"><Sparkles size={small ? 17 : 23} strokeWidth={1.8} /></span>;
}

function sourceName(source: string) {
  try {
    const url = new URL(source);
    const segment = url.pathname.split('/').filter(Boolean).at(-1);
    const title = segment && decodeURIComponent(segment).replace(/^\d+-?/, '').replaceAll('-', ' ');
    return { title: title ? title.charAt(0).toUpperCase() + title.slice(1) : url.hostname, host: url.hostname };
  } catch {
    return { title: 'Source article', host: '' };
  }
}

function MarkdownLink({ href, children }: { href?: string; children?: ReactNode }) {
  const safe = safeHttpUrl(href);
  return safe ? <a href={safe} target="_blank" rel="noopener noreferrer">{children}</a> : <span>{children}</span>;
}

function Message({ message }: { message: ChatMessage }) {
  const [copied, setCopied] = useState(false);
  const copiedTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(copiedTimer.current), []);

  if (message.role === 'user') {
    return <div className="user-message"><div className="user-bubble">{message.text}</div><span className="user-avatar" aria-label="You">Y</span></div>;
  }

  async function copyAnswer() {
    try {
      await navigator.clipboard.writeText(message.text);
      setCopied(true);
      clearTimeout(copiedTimer.current);
      copiedTimer.current = setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <article className={`assistant-message${message.error ? ' message-error' : ''}`} aria-label={message.error ? 'Request error' : 'MiniBot answer'}>
      <BotMark small />
      <div className="answer-content">
        <div className="answer-heading"><strong>MiniBot</strong><span>{message.error ? 'Could not complete request' : 'Knowledge assistant'}</span></div>
        {message.error ? <p role="alert">{message.text}</p> : (
          <>
            <div className="markdown"><ReactMarkdown skipHtml components={{ a: MarkdownLink, img: ({ alt }) => <span className="image-description">[Image{alt ? `: ${alt}` : ''}]</span> }}>{message.text}</ReactMarkdown></div>
            {message.sources.length > 0 ? (
              <div className="sources">
                <div className="sources-heading"><Link2 size={13} /><span>Sources</span><span className="source-count">{message.sources.length}</span></div>
                <div className="source-list">{message.sources.map((source, index) => {
                  const { title, host } = sourceName(source);
                  return <a key={source} className="source-card" href={source} target="_blank" rel="noopener noreferrer"><span className="source-index">{index + 1}</span><span className="source-description"><strong>{title}</strong><span>{host}</span></span><ArrowUpRight size={15} /></a>;
                })}</div>
              </div>
            ) : <p className="no-sources">No source URLs were returned for this answer.</p>}
            <button className="copy-button" type="button" onClick={copyAnswer} aria-label={copied ? 'Answer copied' : 'Copy answer'}>{copied ? <Check size={14} /> : <Copy size={14} />}<span>{copied ? 'Copied' : 'Copy answer'}</span></button>
          </>
        )}
      </div>
    </article>
  );
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [loading, setLoading] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const requestRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const hasMessages = messages.length > 0;

  useEffect(() => () => requestRef.current?.abort(), []);
  useEffect(() => {
    const panel = scrollRef.current;
    if (panel) panel.scrollTo({ top: panel.scrollHeight, behavior: 'smooth' });
  }, [messages, loading]);
  useEffect(() => {
    const field = inputRef.current;
    if (field) {
      field.style.height = 'auto';
      field.style.height = `${Math.min(field.scrollHeight, 150)}px`;
    }
  }, [draft]);
  useEffect(() => {
    if (!loading) return undefined;
    setElapsed(0);
    const timer = setInterval(() => setElapsed((value) => value + 1), 1000);
    return () => clearInterval(timer);
  }, [loading]);

  function newConversation() {
    requestRef.current?.abort();
    requestRef.current = null;
    setMessages([]);
    setDraft('');
    setLoading(false);
    inputRef.current?.focus();
  }

  async function sendQuestion(question: string) {
    const text = question.trim();
    if (!text || text.length > 4000 || requestRef.current) return;
    const controller = new AbortController();
    requestRef.current = controller;
    const timer = setTimeout(() => controller.abort('timeout'), 180000);
    setMessages((current) => [...current, { id: crypto.randomUUID(), role: 'user', text, sources: [] }]);
    setDraft('');
    setLoading(true);
    try {
      const result = await askAssistant(text, controller.signal);
      if (requestRef.current !== controller) return;
      setMessages((current) => [...current, { id: crypto.randomUUID(), role: 'assistant', text: result.answer, sources: result.sources }]);
    } catch (error) {
      if (requestRef.current !== controller) return;
      const message = controller.signal.reason === 'timeout'
        ? 'This request took too long. Your question is ready below if you would like to try again.'
        : error instanceof Error ? error.message : 'Something went wrong. Please try again.';
      setMessages((current) => [...current, { id: crypto.randomUUID(), role: 'assistant', text: message, sources: [], error: true }]);
      setDraft(text);
    } finally {
      clearTimeout(timer);
      if (requestRef.current === controller) {
        requestRef.current = null;
        setLoading(false);
        requestAnimationFrame(() => inputRef.current?.focus());
      }
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendQuestion(draft);
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/" aria-label="MiniBot home"><BotMark small /><span>MiniBot<span className="brand-dot">.</span></span></a>
        <button className="new-chat" type="button" onClick={newConversation}><Plus size={17} /><span>New conversation</span></button>
        <div className="sidebar-section-title">WORKSPACE</div>
        <div className="sidebar-current"><MessageSquare size={16} /><span>Knowledge assistant</span><ChevronRight size={14} /></div>
        <div className="sidebar-note"><BookOpen size={17} /><div><strong>Grounded in your docs</strong><p>Support articles become clear, actionable answers.</p></div></div>
        <div className="sidebar-bottom"><span className="gemini-symbol" aria-hidden="true">✦</span><div><strong>Gemini File Search</strong></div></div>
      </aside>

      <main className="main-panel">
        <header className="topbar"><div><span className="breadcrumb">Workspace</span><ChevronRight size={13} /><strong>Knowledge assistant</strong></div><span className="demo-label">MiniBot Clone <span>DEMO</span><button className="mobile-new-chat" type="button" onClick={newConversation} aria-label="New conversation"><Plus size={18} /></button></span></header>
        <div className={`conversation-area${hasMessages ? ' has-messages' : ''}`} ref={scrollRef}>
          {!hasMessages ? (
            <section className="welcome" aria-labelledby="welcome-title">
              <div className="welcome-icon"><BotMark /><span className="orbit-dot" /></div>
              <div className="eyebrow">YOUR KNOWLEDGE, SIMPLIFIED</div>
              <h1 id="welcome-title">A little help.<br /><span>A clear answer.</span></h1>
              <p className="welcome-description">Ask about your screens, content, or setup.<br />Get answers grounded in your support documentation.</p>
              <div className="suggestions">{SUGGESTIONS.map(({ icon: Icon, title, question }) => <button className="suggestion" type="button" key={title} onClick={() => void sendQuestion(question)}><Icon size={19} strokeWidth={1.6} /><span>{title}</span><ArrowUpRight size={15} /></button>)}</div>
              <p className="welcome-hint"><BookOpen size={13} /> Answers with sources, so you can go a little deeper.</p>
            </section>
          ) : (
            <div className="message-list" role="log" aria-label="Conversation" aria-live="polite" aria-relevant="additions">
              <div className="conversation-start"><span />Today<span /></div>
              {messages.map((message) => <Message key={message.id} message={message} />)}
              {loading && <div className="assistant-message pending-message" role="status"><BotMark small /><div><div className="answer-heading"><strong>MiniBot</strong><span>Knowledge assistant</span></div><div className="pending-text"><LoaderCircle size={16} className="spin" /><span>{elapsed >= 20 ? 'Still waiting for the assistant…' : 'Waiting for an answer from your docs…'}</span><span className="elapsed">{elapsed}s</span></div><div className="thinking-dots" aria-hidden="true"><i /><i /><i /></div></div></div>}
            </div>
          )}
        </div>
        <div className="composer-area">
          <form className={`composer${loading ? ' composer-busy' : ''}`} onSubmit={submit} aria-label="Ask MiniBot">
            <label className="sr-only" htmlFor="question">Your question</label>
            <textarea id="question" ref={inputRef} rows={1} maxLength={4000} value={draft} disabled={loading} placeholder="Ask MiniBot anything about your docs…" onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} />
            <div className="composer-bottom"><span><Sparkles size={13} /> Powered by your knowledge base</span><div>{draft.length > 3500 && <span className="character-count">{draft.length}/4000</span>}<button className="send-button" type="submit" disabled={loading || !draft.trim()} aria-label="Send message">{loading ? <LoaderCircle size={18} className="spin" /> : <ArrowUp size={20} />}</button></div></div>
          </form>
          <div className="composer-note"><span><ShieldCheck size={12} /> API key stays on the server</span><span>MiniBot can make mistakes. Check the sources.</span><span className="keyboard-note">Enter to send <span>·</span> Shift + Enter for a new line</span></div>
        </div>
      </main>
    </div>
  );
}
