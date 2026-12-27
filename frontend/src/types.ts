export type DocType = "invoice" | "contract" | "technical_report";
export type DocStatus = "valid" | "has_warnings" | "has_errors";
export type Severity = "error" | "warning";

export interface Inconsistency {
  field: string;
  severity: Severity;
  code: string;
  message: string;
}

export interface Invoice {
  document_number: string | null;
  issue_date: string | null;
  issuer_name: string | null;
  issuer_tax_id: string | null;
  recipient_name: string | null;
  recipient_tax_id: string | null;
  currency: string;
  items: { description: string; quantity: number; unit_price: number; total_price: number }[];
  subtotal: number | null;
  taxes: number | null;
  total_amount: number;
}

export interface Contract {
  contract_code: string | null;
  title: string | null;
  parties: { name: string; tax_id: string | null; role: string | null }[];
  start_date: string | null;
  end_date: string | null;
  total_value: number | null;
  currency: string | null;
  payment_terms: string | null;
  obligations: string[];
  termination_clauses: string[];
}

export type ParameterStatus = "within_limit" | "out_of_limit" | "not_evaluated";

export interface TechnicalReport {
  report_code: string | null;
  issue_date: string | null;
  subject: string | null;
  responsible_name: string | null;
  responsible_registration: string | null;
  parameters: {
    name: string;
    measured_value: string;
    unit: string | null;
    reference_limit: string | null;
    status: ParameterStatus;
  }[];
  conclusion: string | null;
}

export interface DocumentSummary {
  id: number;
  doc_type: DocType;
  file_name: string;
  mime_type: string;
  file_size: number;
  sha256: string;
  status: DocStatus;
  llm_model: string;
  latency_ms: number;
  created_at: string;
  inconsistencies: Inconsistency[];
}

export type DocumentDetail = DocumentSummary &
  (
    | { doc_type: "invoice"; raw_json: Invoice }
    | { doc_type: "contract"; raw_json: Contract }
    | { doc_type: "technical_report"; raw_json: TechnicalReport }
  );

export interface DocumentPage {
  items: DocumentSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface Health {
  status: "ok" | "unavailable";
  database: "ok" | "unavailable";
  llm: { configured: boolean; model: string | null };
}

export interface Filters {
  doc_type: DocType | "";
  status: DocStatus | "";
  q: string;
}

export type ProviderId =
  | "nvidia_nim"
  | "groq"
  | "openrouter"
  | "openai"
  | "ollama"
  | "lm_studio"
  | "custom";

export interface Provider {
  id: ProviderId;
  label: string;
  kind: "external" | "local" | "custom";
  base_url: string | null;
  requires_api_key: boolean;
  models: { id: string; supports_vision: boolean }[];
}

export interface Providers {
  providers: Provider[];
  active: {
    provider: ProviderId;
    base_url: string | null;
    model: string | null;
    supports_vision: boolean;
    configured: boolean;
  };
  api_key_configured: boolean;
}

/** IA escolhida nesta aba; sem ela, vale a configuração do servidor. */
export interface LLMChoice {
  provider: ProviderId;
  base_url: string;
  model: string;
  api_key: string;
}

export interface ConnectionTest {
  ok: boolean;
  latency_ms: number;
  provider: ProviderId;
  model: string | null;
  error: string | null;
}
