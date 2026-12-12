export interface RHealthResult {
  configured: boolean;
  connected: boolean;
  baseUrlMasked: string | null;
  status: 'connected' | 'unconfigured' | 'unreachable' | 'error';
  message: string;
  rVersion?: string;
  packages?: Record<string, string>;
  externalPipelines?: Record<string, { method: string; available: boolean; reason: string }>;
}

function getBaseUrl(): string | null {
  const raw = process.env.R_API_BASE_URL?.trim();
  if (!raw) return null;
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null;
    return parsed.toString().replace(/\/+$/, '');
  } catch {
    return null;
  }
}

function maskUrl(urlStr: string): string {
  try {
    const u = new URL(urlStr);
    return `${u.protocol}//${u.host}`;
  } catch {
    return '[configured]';
  }
}

function buildHeaders(): Record<string, string> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  };
  const token = process.env.R_API_TOKEN?.trim();
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

export async function checkRHealth(): Promise<RHealthResult> {
  const baseUrl = getBaseUrl();
  if (!baseUrl) {
    return {
      configured: false,
      connected: false,
      baseUrlMasked: null,
      status: 'unconfigured',
      message:
        'R_API_BASE_URL is not configured on the server. Set R_API_BASE_URL (e.g. http://127.0.0.1:8000) to enable R Plumber scientific calculations.',
    };
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 3500);
  try {
    const resp = await fetch(`${baseUrl}/health`, {
      method: 'GET',
      headers: buildHeaders(),
      signal: controller.signal,
    });
    clearTimeout(timeout);

    if (!resp.ok) {
      return {
        configured: true,
        connected: false,
        baseUrlMasked: maskUrl(baseUrl),
        status: 'error',
        message: `R Plumber API responded with HTTP ${resp.status}. Scientific processing is paused until the R service is healthy.`,
      };
    }

    const data = (await resp.json()) as any;
    return {
      configured: true,
      connected: Boolean(data?.ok),
      baseUrlMasked: maskUrl(baseUrl),
      status: data?.ok ? 'connected' : 'error',
      message: data?.ok
        ? 'Connected to ShoreShift R Plumber scientific engine.'
        : 'R Plumber engine responded with non-OK status.',
      rVersion: data?.provenance?.r_version,
      packages: data?.provenance?.packages,
      externalPipelines: data?.external_pipelines,
    };
  } catch (err: any) {
    clearTimeout(timeout);
    return {
      configured: true,
      connected: false,
      baseUrlMasked: maskUrl(baseUrl),
      status: 'unreachable',
      message: `Cannot reach R Plumber API at ${maskUrl(baseUrl)} (${err?.name === 'AbortError' ? 'connection timeout' : err?.message || 'connection refused'}). Start R Plumber via 'Rscript start_api.R' in /r-engine.`,
    };
  }
}

export async function forwardToR(
  endpointPath: string,
  method: 'GET' | 'POST',
  payload?: unknown
): Promise<{ status: number; body: any }> {
  const baseUrl = getBaseUrl();
  if (!baseUrl) {
    return {
      status: 503,
      body: {
        ok: false,
        error: {
          code: 'R_ENGINE_UNCONFIGURED',
          message:
            'R_API_BASE_URL is not configured. Scientific calculations require a live R Plumber engine and are never fabricated in JavaScript.',
        },
      },
    };
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 120000);

  try {
    const resp = await fetch(`${baseUrl}${endpointPath}`, {
      method,
      headers: buildHeaders(),
      body: method === 'POST' ? JSON.stringify(payload ?? {}) : undefined,
      signal: controller.signal,
    });
    clearTimeout(timeout);

    const text = await resp.text();
    let parsed: any;
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = { ok: false, error: { code: 'INVALID_R_RESPONSE', message: text || 'Non-JSON response from R engine' } };
    }

    return { status: resp.status, body: parsed };
  } catch (err: any) {
    clearTimeout(timeout);
    return {
      status: 503,
      body: {
        ok: false,
        error: {
          code: 'R_ENGINE_UNREACHABLE',
          message: `Failed to connect to R Plumber API (${err?.message || 'network error'}). Ensure R Plumber is running at R_API_BASE_URL.`,
        },
      },
    };
  }
}
