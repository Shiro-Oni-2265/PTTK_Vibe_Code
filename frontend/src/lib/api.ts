import type { ApiErrorPayload } from '@/types/api';

let cachedCsrfToken: string | null = null;

export function setCsrfToken(token: string | null) {
  cachedCsrfToken = token;
}

export function getCsrfToken(): string | null {
  if (cachedCsrfToken) return cachedCsrfToken;
  const match = document.cookie.match(/(?:^|;\s*)bm_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

export class ApiError extends Error {
  status: number;
  code: string;
  fieldErrors?: Record<string, string>;
  extra?: Record<string, unknown>;

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.message || 'Đã xảy ra lỗi khi kết nối máy chủ.');
    this.status = status;
    this.code = payload.code || 'API_ERROR';
    this.fieldErrors = payload.field_errors;
    this.extra = payload.extra;
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers || {});

  if (!(options.body instanceof FormData) && options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const csrf = getCsrfToken();
    if (csrf) {
      headers.set('X-CSRF-Token', csrf);
    }
  }

  const res = await fetch(path, {
    ...options,
    method,
    headers,
    credentials: 'include',
  });

  if (!res.ok) {
    let payload: ApiErrorPayload = {
      code: `HTTP_${res.status}`,
      message: res.status === 401 ? 'Phiên đăng nhập đã hết hạn.' : 'Yêu cầu không thành công.',
    };
    try {
      const data = await res.json();
      if (data && typeof data === 'object') {
        payload = {
          code: data.code || payload.code,
          message: data.message || data.detail || payload.message,
          field_errors: data.field_errors,
          extra: data.extra,
        };
      }
    } catch {
      // ignore non-JSON body
    }

    if (res.status === 401 && !path.includes('/auth/me') && !path.includes('/auth/login')) {
      window.dispatchEvent(new CustomEvent('bm:session-expired'));
    }

    throw new ApiError(res.status, payload);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export async function uploadImageFile(file: File, subfolder: 'products' | 'returns' | 'general' = 'general'): Promise<string> {
  const fd = new FormData();
  fd.append('file', file);
  const res = await apiRequest<{ url: string }>(`/api/v1/uploads/image?subfolder=${subfolder}`, {
    method: 'POST',
    body: fd,
  });
  return res.url;
}
