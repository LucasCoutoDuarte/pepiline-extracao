import { ChevronLeft, ChevronRight, Download, Search, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";

import { deleteDocument, exportUrl, getDocument, listDocuments } from "../api";
import { DOC_TYPE_LABEL, formatDateTime, STATUS_LABEL } from "../format";
import type { DocStatus, DocType, DocumentDetail, DocumentPage, DocumentSummary, Filters } from "../types";
import { StatusBadge } from "./Badges";

const PAGE_SIZE = 10;
const NO_FILTERS: Filters = { doc_type: "", status: "", q: "" };

interface Props {
  onOpen: (document: DocumentDetail) => void;
  onDeleted: (id: number) => void;
}

export function DocumentsTable({ onOpen, onDeleted }: Props) {
  const [filters, setFilters] = useState(NO_FILTERS);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0);
  const [result, setResult] = useState<DocumentPage | null>(null);
  const [error, setError] = useState<string | null>(null);

  function changeFilters(changes: Partial<Filters>) {
    setFilters((current) => ({ ...current, ...changes }));
    setPage(1);
  }

  useEffect(() => {
    if (search === filters.q) return;
    const timer = setTimeout(() => changeFilters({ q: search }), 300);
    return () => clearTimeout(timer);
  }, [search, filters.q]);

  useEffect(() => {
    let current = true;
    listDocuments(filters, page, PAGE_SIZE).then(
      (data) => {
        if (!current) return;
        setError(null);
        // Excluir o último item de uma página deixa a página atual vazia.
        if (data.items.length === 0 && page > 1) setPage(page - 1);
        else setResult(data);
      },
      (cause: Error) => current && setError(cause.message),
    );
    return () => {
      current = false;
    };
  }, [filters, page, reload]);

  async function open(id: number) {
    try {
      onOpen(await getDocument(id));
    } catch (cause) {
      setError((cause as Error).message);
    }
  }

  async function remove(document: DocumentSummary) {
    if (!window.confirm(`Excluir "${document.file_name}"? Esta ação não pode ser desfeita.`)) return;
    try {
      await deleteDocument(document.id);
      onDeleted(document.id);
      setReload((count) => count + 1);
    } catch (cause) {
      setError((cause as Error).message);
    }
  }

  const total = result?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const filtered = Object.values(filters).some(Boolean);

  return (
    <section className="panel" aria-label="Documentos salvos">
      <div className="flex flex-wrap items-center gap-2 border-b border-stone-200 p-3">
        <div className="relative min-w-56 flex-1">
          <Search size={16} className="absolute top-2.5 left-3 text-stone-500" aria-hidden />
          <input
            type="search"
            className="field w-full pl-9"
            placeholder="Buscar por nome, número, CNPJ…"
            aria-label="Buscar documentos"
            maxLength={200}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>
        <select
          className="field"
          aria-label="Filtrar por tipo"
          value={filters.doc_type}
          onChange={(event) => changeFilters({ doc_type: event.target.value as DocType | "" })}
        >
          <option value="">Todos os tipos</option>
          {Object.entries(DOC_TYPE_LABEL).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        <select
          className="field"
          aria-label="Filtrar por status"
          value={filters.status}
          onChange={(event) => changeFilters({ status: event.target.value as DocStatus | "" })}
        >
          <option value="">Todos os status</option>
          {Object.entries(STATUS_LABEL).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        {(["csv", "json"] as const).map((format) => (
          <a key={format} className="btn" href={exportUrl(filters, format)} download>
            <Download size={16} aria-hidden />
            Exportar .{format}
          </a>
        ))}
      </div>

      {error && (
        <p role="alert" className="bg-red-50 px-4 py-3 text-sm text-red-900">
          {error}
        </p>
      )}

      {result?.items.length === 0 && (
        <p className="px-4 py-12 text-center text-sm text-stone-600">
          {filtered
            ? "Nenhum documento corresponde aos filtros."
            : "Nenhum documento salvo. Envie um arquivo ou carregue os 3 exemplos."}
        </p>
      )}

      {result && result.items.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-stone-200 text-xs text-stone-600">
              <tr>
                {["Arquivo", "Tipo", "Status", "Inconsistências", "Processado em"].map((column) => (
                  <th key={column} scope="col" className="px-4 py-2 font-medium whitespace-nowrap">
                    {column}
                  </th>
                ))}
                <th scope="col">
                  <span className="sr-only">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {result.items.map((document) => (
                <tr key={document.id} className="hover:bg-stone-50">
                  <td className="px-4 py-2">
                    <button
                      type="button"
                      className="text-left font-medium break-all text-teal-900 underline-offset-2 hover:underline"
                      onClick={() => void open(document.id)}
                    >
                      {document.file_name}
                    </button>
                  </td>
                  <td className="px-4 py-2 whitespace-nowrap">{DOC_TYPE_LABEL[document.doc_type]}</td>
                  <td className="px-4 py-2">
                    <StatusBadge status={document.status} />
                  </td>
                  <td className="px-4 py-2 tabular-nums">{document.inconsistencies.length}</td>
                  <td className="px-4 py-2 whitespace-nowrap tabular-nums">
                    {formatDateTime(document.created_at)}
                  </td>
                  <td className="px-2 py-2 text-right">
                    <button
                      type="button"
                      className="rounded p-2 text-stone-600 hover:bg-red-50 hover:text-red-800"
                      aria-label={`Excluir ${document.file_name}`}
                      onClick={() => void remove(document)}
                    >
                      <Trash2 size={16} aria-hidden />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="flex items-center justify-between border-t border-stone-200 px-4 py-2 text-sm text-stone-700">
        <span>
          {total} {total === 1 ? "documento" : "documentos"}
        </span>
        <span className="flex items-center gap-2">
          <button
            type="button"
            className="btn p-2"
            aria-label="Página anterior"
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
          >
            <ChevronLeft size={16} aria-hidden />
          </button>
          {page} de {pages}
          <button
            type="button"
            className="btn p-2"
            aria-label="Próxima página"
            disabled={page >= pages}
            onClick={() => setPage(page + 1)}
          >
            <ChevronRight size={16} aria-hidden />
          </button>
        </span>
      </div>
    </section>
  );
}
