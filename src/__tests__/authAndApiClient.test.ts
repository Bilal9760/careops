import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiRequest, configureApiClient } from '../services/api';

describe('API client and auth token handling', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    configureApiClient({ getToken: async () => null, onUnauthorized: () => {} });
  });

  it('attaches Bearer JWT and Idempotency-Key on authenticated POST requests', async () => {
    configureApiClient({ getToken: async () => 'test-jwt-token' });
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      })
    );
    vi.stubGlobal('fetch', fetchMock);

    const res = await apiRequest<{ ok: boolean }>('/api/v1/tasks', {
      method: 'POST',
      body: { title: 'Test task' },
    });

    expect(res.ok).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [, init] = fetchMock.mock.calls[0];
    const headers = init.headers as Record<string, string>;
    expect(headers.Authorization).toBe('Bearer test-jwt-token');
    expect(headers['Idempotency-Key']).toBeTruthy();
  });

  it('throws 401 and triggers onUnauthorized when token is missing or expired', async () => {
    const onUnauthorized = vi.fn();
    configureApiClient({ getToken: async () => null, onUnauthorized });

    await expect(apiRequest('/api/v1/auth/me')).rejects.toMatchObject({
      status: 401,
      code: 'unauthenticated',
    });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it('parses structured backend error envelope and invokes onUnauthorized on 401 response', async () => {
    const onUnauthorized = vi.fn();
    configureApiClient({ getToken: async () => 'expired-token', onUnauthorized });

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: { code: 'token_expired', message: 'Authentication token expired.' },
          }),
          { status: 401, headers: { 'content-type': 'application/json' } }
        )
      )
    );

    await expect(apiRequest('/api/v1/workflows')).rejects.toBeInstanceOf(ApiError);
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });
});
