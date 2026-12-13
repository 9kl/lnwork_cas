export class ApiError extends Error {
  status: number;
  code: number;
  data: Record<string, unknown> | null;

  constructor(
    message: string,
    status: number,
    code: number = -1,
    data: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.data = data;
  }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  token?: string;
  suppressUnauthorizedEvent?: boolean;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (options.token) {
    headers['Authorization'] = `Bearer ${options.token}`;
  }

  const resp = await fetch(path, {
    method: options.method || 'GET',
    headers,
    credentials: 'include',
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });

  const text = await resp.text();
  let parsed: { code?: number; message?: string; error?: string; data?: unknown } = {};
  try {
    parsed = text ? JSON.parse(text) : {};
  } catch {
    throw new ApiError(`请求失败 (HTTP ${resp.status})`, resp.status);
  }

  if (!resp.ok || parsed.code !== 0) {
    const msg = parsed.error || parsed.message || `请求失败 (HTTP ${resp.status})`;
    if (resp.status === 401 && !options.suppressUnauthorizedEvent) {
      window.dispatchEvent(new CustomEvent('cas:unauthorized'));
    }
    throw new ApiError(
      msg,
      resp.status,
      typeof parsed.code === 'number' ? parsed.code : resp.status,
      (parsed.data as Record<string, unknown> | null) ?? null,
    );
  }

  return parsed.data as T;
}
