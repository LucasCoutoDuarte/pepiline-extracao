import { Check, CircleCheck, Copy } from "lucide-react";
import { useState } from "react";

import { DOC_TYPE_LABEL, formatBytes, formatDateTime } from "../format";
import type { DocumentDetail } from "../types";
import { SeverityBadge, StatusBadge } from "./Badges";
import { StructuredData } from "./StructuredData";

export function AuditPanel({ document }: { document: DocumentDetail }) {
  const [view, setView] = useState<"fields" | "json">("fields");
  const issues = document.inconsistencies;

  const metadata: [string, string][] = [
    ["Tipo", DOC_TYPE_LABEL[document.doc_type]],
    ["Processado em", formatDateTime(document.created_at)],
    ["Modelo", document.llm_model === "mock" ? "Exemplo offline (sem LLM)" : document.llm_model],
    ["Latência", `${document.latency_ms.toLocaleString("pt-BR")} ms`],
    ["Tamanho", formatBytes(document.file_size)],
    ["SHA-256", document.sha256],
  ];

  return (
    <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[22rem_minmax(0,1fr)]">
      <aside className="panel min-w-0 divide-y divide-stone-200">
        <div className="space-y-2 p-4">
          <h2 className="font-semibold break-all">{document.file_name}</h2>
          <StatusBadge status={document.status} />
        </div>

        <section className="p-4" aria-label="Inconsistências">
          <h3 className="mb-3 text-sm font-semibold">
            Inconsistências{issues.length > 0 && ` (${issues.length})`}
          </h3>
          {issues.length === 0 ? (
            <p className="flex gap-2 text-sm text-stone-700">
              <CircleCheck size={18} className="shrink-0 text-emerald-700" aria-hidden />
              Nenhuma inconsistência encontrada pelas regras.
            </p>
          ) : (
            <ul className="space-y-4">
              {issues.map((issue, index) => (
                <li key={index} className="space-y-1 text-sm">
                  <SeverityBadge severity={issue.severity} />
                  <p>{issue.message}</p>
                  <p className="font-mono text-xs break-all text-stone-600">
                    {issue.field} · {issue.code}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>

        <dl className="space-y-2 p-4 text-sm">
          {metadata.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4">
              <dt className="shrink-0 text-stone-600">{label}</dt>
              <dd className="truncate text-right" title={value}>
                {value}
              </dd>
            </div>
          ))}
        </dl>
      </aside>

      <section className="panel min-w-0" aria-label="Dados estruturados">
        <div className="flex gap-1 border-b border-stone-200 px-2" role="tablist">
          {(["fields", "json"] as const).map((id) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={view === id}
              onClick={() => setView(id)}
              className={`-mb-px border-b-2 px-3 py-3 text-sm font-medium ${
                view === id
                  ? "border-teal-900 text-teal-900"
                  : "border-transparent text-stone-600 hover:text-stone-900"
              }`}
            >
              {id === "fields" ? "Campos" : "JSON validado"}
            </button>
          ))}
        </div>
        <div role="tabpanel" className="p-3 sm:p-4">
          {view === "fields" ? (
            <StructuredData document={document} />
          ) : (
            <JsonView value={JSON.stringify(document.raw_json, null, 2)} />
          )}
        </div>
      </section>
    </div>
  );
}

function JsonView({ value }: { value: string }) {
  const [feedback, setFeedback] = useState<"copied" | "failed" | null>(null);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setFeedback("copied");
    } catch {
      setFeedback("failed");
    }
    setTimeout(() => setFeedback(null), 2500);
  }

  return (
    <>
      <div className="mb-3 flex items-center justify-end gap-3">
        {feedback === "failed" && (
          <span role="alert" className="text-sm text-red-800">
            O navegador bloqueou a cópia. Selecione o texto abaixo.
          </span>
        )}
        <button type="button" className="btn" onClick={() => void copy()}>
          {feedback === "copied" ? <Check size={16} aria-hidden /> : <Copy size={16} aria-hidden />}
          {feedback === "copied" ? "Copiado" : "Copiar JSON"}
        </button>
      </div>
      <pre className="max-h-[36rem] overflow-auto rounded-md bg-stone-900 p-4 text-xs leading-relaxed text-stone-100">
        {value}
      </pre>
    </>
  );
}
