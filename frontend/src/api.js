const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

let authTokenGetter = null;

export const setTokenGetter = (getter) => {
  authTokenGetter = getter;
};

async function getHeaders(headers = {}) {
  const defaultHeaders = {
    'Content-Type': 'application/json',
    ...headers,
  };

  if (authTokenGetter) {
    const token = await authTokenGetter();
    if (token) {
      defaultHeaders['Authorization'] = `Bearer ${token}`;
    }
  }

  return defaultHeaders;
}

/**
 * Helper to handle NDJSON streaming responses from the FastAPI backend.
 */
export async function streamRequest(endpoint, options, onChunk, onMetadata) {
  const headers = await getHeaders(options.headers);
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: 'Network response was not ok' }));
    throw new Error(errorData.detail || 'Request failed');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let isFirstChunk = true;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    const chunk = decoder.decode(value, { stream: true });
    const lines = chunk.split('\n');

    for (const line of lines) {
      if (!line.trim()) continue;

      if (isFirstChunk) {
        try {
          const metadata = JSON.parse(line);
          if (metadata.case_id) {
            onMetadata(metadata);
            isFirstChunk = false;
            continue;
          }
        } catch (e) {
          isFirstChunk = false;
        }
      }
      onChunk(line);
    }
  }
}

/**
 * Standard API client for JSON requests
 */
export const api = {
  get: async (endpoint) => {
    const headers = await getHeaders();
    const response = await fetch(`${API_BASE_URL}${endpoint}`, { headers });
    if (!response.ok) throw new Error('GET request failed');
    return response.json();
  },
  post: async (endpoint, data) => {
    const headers = await getHeaders();
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: 'POST',
      headers,
      body: JSON.stringify(data),
    });
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      const error = new Error(errorData.detail || 'POST request failed');
      error.status = response.status;
      error.detail = errorData.detail;
      throw error;
    }
    return response.json();
  },
  patch: async (endpoint, data) => {
    const headers = await getHeaders();
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: 'PATCH',
      headers,
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('PATCH request failed');
    return response.json();
  },
  delete: async (endpoint) => {
    const headers = await getHeaders();
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: 'DELETE',
      headers,
    });
    if (!response.ok) throw new Error('DELETE request failed');
    // Usually 204 No Content for delete, handle empty response gracefully
    return response.status === 204 ? null : response.json().catch(() => null);
  },
  // Multipart form-data upload (for /ingest)
  postForm: async (endpoint, formData) => {
    // Don't set Content-Type — browser sets it with boundary automatically
    const authHeaders = {};
    if (authTokenGetter) {
      const token = await authTokenGetter();
      if (token) authHeaders['Authorization'] = `Bearer ${token}`;
    }
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: 'POST',
      headers: authHeaders,
      body: formData,
    });
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || 'Upload failed');
    }
    return response.json();
  },
};
