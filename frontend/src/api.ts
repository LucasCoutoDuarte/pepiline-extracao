import type { DocType, DocumentDetail, DocumentPage, Filters, Health } from "./types";

const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly documentId?: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, init);
  } catch {
    throw new ApiError("Não foi possível conectar à API. Verifique se o backend está no ar.");
  }
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok || body === null) {
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new ApiError(detail ?? `A API respondeu com erro ${response.status}.`, body?.document_id);
  }
  return body as T;
}

function filterParams(filters: Filters, extra: Record<string, string>): URLSearchParams {
  const entries = Object.entries({ ...filters, ...extra }).filter(([, value]) => value.trim());
  return new URLSearchParams(entries);
}

export function extractDocument(file: File, docType: DocType | "auto"): Promise<DocumentDetail> {
  const body = new FormData();
  body.append("file", file);
  body.append("doc_type", docType);
  return request("/documents/extract", { method: "POST", body });
}

export const loadSamples = () =>
  request<DocumentDetail[]>("/documents/load-samples", { method: "POST" });

export const getDocument = (id: number) => request<DocumentDetail>(`/documents/${id}`);

export const deleteDocument = (id: number) =>
  request<void>(`/documents/${id}`, { method: "DELETE" });

export const listDocuments = (filters: Filters, page: number, pageSize: number) =>
  request<DocumentPage>(
    `/documents?${filterParams(filters, { page: String(page), page_size: String(pageSize) })}`,
  );

export const exportUrl = (filters: Filters, format: "csv" | "json") =>
  `${BASE}/documents/export?${filterParams(filters, { format })}`;

/** O /health responde 503 com corpo válido quando o banco está fora. */
export async function getHealth(): Promise<Health | null> {
  try {
    const body = await (await fetch(`${BASE}/health`)).json();
    return body?.llm ? (body as Health) : null;
  } catch {
    return null;
  }
}
