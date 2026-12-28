export interface AskRequest {
  question: string;
}

export interface AskResponse {
  answer: string;
  sources: string[];
}

export function safeHttpUrl(value: unknown): string | null {
  if (typeof value !== 'string') return null;
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) ? url.href : null;
  } catch {
    return null;
  }
}

export async function askAssistant(question: string, signal: AbortSignal): Promise<AskResponse> {
  const payload: AskRequest = { question };
  let response: Response;
  try {
    response = await fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal,
    });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new Error('Could not reach the API. Check that the FastAPI server is running.');
  }

  const raw: unknown = await response.json().catch(() => null);
  const body = typeof raw === 'object' && raw !== null
    ? raw as Record<string, unknown>
    : null;
  if (!response.ok) {
    const detail = typeof body?.detail === 'string' ? body.detail : null;
    const fallback = response.status === 504
      ? 'The assistant timed out. Please try again.'
      : 'The assistant is unavailable. Check the API server and try again.';
    throw new Error(detail || fallback);
  }
  if (!body || typeof body.answer !== 'string' || !body.answer.trim() || !Array.isArray(body.sources)) {
    throw new Error('The API returned an unexpected response. Please try again.');
  }
  const sources = body.sources
    .map(safeHttpUrl)
    .filter((source): source is string => source !== null);
  return {
    answer: body.answer,
    sources: [...new Set(sources)].slice(0, 3),
  };
}
