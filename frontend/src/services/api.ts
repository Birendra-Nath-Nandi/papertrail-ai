import type {
  AnswerRequest,
  AnswerResponse,
  AuthResponse,
  Collection,
  CollectionDetail,
  DocumentListResponse,
  DocumentInsights,
  DocumentPagesResponse,
  DocumentRecord,
  DocumentSummary,
  Meta,
  SearchRequest,
  SearchResponse,
  User,
} from "../types/api";

const API_BASE = import.meta.env.VITE_API_URL ?? "/api/v1";

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function detailToMessage(detail: unknown): string | null {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) {
          const location = Array.isArray((item as { loc?: unknown }).loc)
            ? (item as { loc: Array<string | number> }).loc
                .filter((part) => typeof part === "string" && part !== "body")
                .join(" ")
            : "";
          return `${location ? `${location}: ` : ""}${String((item as { msg: unknown }).msg)}`;
        }
        return String(item);
      })
      .filter(Boolean);
    if (messages.length) return messages.join(" ");
  }
  return null;
}

async function parseError(response: Response): Promise<ApiError> {
  let detail: unknown = null;
  let code: string | undefined;
  try {
    const body = await response.json();
    detail = body?.detail;
    code = body?.code;
  } catch {
    detail = null;
  }
  const message =
    detailToMessage(detail) ??
    (response.status === 401
      ? "Please sign in again."
      : `Request failed (${response.status}).`);
  return new ApiError(message, response.status, code);
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch {
    throw new ApiError("Cannot reach the server. Is the API running?", 0);
  }
  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function jsonBody(value: unknown): string {
  return JSON.stringify(value);
}

export const api = {
  auth: {
    register(email: string, password: string) {
      return request<AuthResponse>("/auth/register", {
        method: "POST",
        body: jsonBody({ email, password }),
      });
    },
    login(email: string, password: string) {
      return request<AuthResponse>("/auth/login", {
        method: "POST",
        body: jsonBody({ email, password }),
      });
    },
    me(token: string) {
      return request<User>("/auth/me", {}, token);
    },
  },
  documents: {
    list(
      token: string,
      params: { q?: string; status?: string; limit?: number; offset?: number } = {},
    ) {
      const search = new URLSearchParams();
      if (params.q) search.set("q", params.q);
      if (params.status) search.set("status", params.status);
      if (params.limit) search.set("limit", String(params.limit));
      if (params.offset) search.set("offset", String(params.offset));
      const query = search.toString();
      return request<DocumentListResponse>(
        `/documents${query ? `?${query}` : ""}`,
        {},
        token,
      );
    },
    get(token: string, id: string) {
      return request<DocumentRecord>(`/documents/${id}`, {}, token);
    },
    pages(token: string, id: string) {
      return request<DocumentPagesResponse>(`/documents/${id}/pages`, {}, token);
    },
    remove(token: string, id: string) {
      return request<void>(`/documents/${id}`, { method: "DELETE" }, token);
    },
    rename(token: string, id: string, title: string) {
      return request<DocumentRecord>(
        `/documents/${id}`,
        { method: "PATCH", body: jsonBody({ title }) },
        token,
      );
    },
    reprocess(token: string, id: string) {
      return request<DocumentRecord>(`/documents/${id}/reprocess`, { method: "POST" }, token);
    },
    async download(token: string, id: string, filename: string) {
      const response = await fetch(`${API_BASE}/documents/${id}/file`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw await parseError(response);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    },
    upload(
      token: string,
      file: File,
      title: string,
      onProgress?: (percent: number) => void,
    ) {
      return new Promise<DocumentRecord>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", `${API_BASE}/documents`);
        xhr.setRequestHeader("Authorization", `Bearer ${token}`);
        xhr.upload.addEventListener("progress", (event) => {
          if (event.lengthComputable && onProgress) {
            onProgress(Math.round((event.loaded / event.total) * 100));
          }
        });
        xhr.addEventListener("load", () => {
          let body: unknown = null;
          try {
            body = JSON.parse(xhr.responseText);
          } catch {
            body = null;
          }
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(body as DocumentRecord);
            return;
          }
          const failure = body as { detail?: unknown; code?: string } | null;
          reject(
            new ApiError(
              detailToMessage(failure?.detail) ?? `Upload failed (${xhr.status}).`,
              xhr.status,
              failure?.code,
            ),
          );
        });
        xhr.addEventListener("error", () =>
          reject(new ApiError("The upload connection failed.", 0)),
        );
        const form = new FormData();
        form.append("file", file);
        if (title.trim()) form.append("title", title.trim());
        xhr.send(form);
      });
    },
  },
  collections: {
    list(token: string) {
      return request<Collection[]>("/collections", {}, token);
    },
    create(token: string, name: string, description?: string) {
      return request<Collection>(
        "/collections",
        { method: "POST", body: jsonBody({ name, description }) },
        token,
      );
    },
    get(token: string, id: string) {
      return request<CollectionDetail>(`/collections/${id}`, {}, token);
    },
    remove(token: string, id: string) {
      return request<void>(`/collections/${id}`, { method: "DELETE" }, token);
    },
    addDocuments(token: string, id: string, documentIds: string[]) {
      return request<CollectionDetail>(
        `/collections/${id}/documents`,
        { method: "POST", body: jsonBody({ document_ids: documentIds }) },
        token,
      );
    },
    removeDocument(token: string, id: string, documentId: string) {
      return request<void>(`/collections/${id}/documents/${documentId}`, { method: "DELETE" }, token);
    },
  },
  search(token: string, payload: SearchRequest) {
    return request<SearchResponse>("/search", {
      method: "POST",
      body: jsonBody(payload),
    }, token);
  },
  answer(token: string, payload: AnswerRequest) {
    return request<AnswerResponse>("/answer", {
      method: "POST",
      body: jsonBody(payload),
    }, token);
  },
  insights(token: string, documentId: string, refresh = false) {
    return request<DocumentInsights>(
      `/documents/${documentId}/insights${refresh ? "?refresh=true" : ""}`,
      { method: "POST" },
      token,
    );
  },
  meta() {
    return request<Meta>("/meta");
  },
  async allReadyDocuments(token: string): Promise<DocumentSummary[]> {
    const response = await request<DocumentListResponse>(
      "/documents?status=ready&limit=100",
      {},
      token,
    );
    return response.items.map((item) => ({
      id: item.id,
      title: item.title,
      page_count: item.page_count,
      processing_status: item.processing_status,
      created_at: item.created_at,
    }));
  },
};

export { API_BASE };
