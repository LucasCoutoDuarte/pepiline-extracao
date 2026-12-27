import { FileUp, FlaskConical, LoaderCircle } from "lucide-react";
import { useState, type DragEvent } from "react";

import { ApiError, extractDocument, getDocument, loadSamples } from "../api";
import type { DocType, DocumentDetail, LLMChoice } from "../types";

const TYPES: { value: DocType | "auto"; label: string }[] = [
  { value: "auto", label: "Automático" },
  { value: "invoice", label: "Nota Fiscal" },
  { value: "contract", label: "Contrato" },
  { value: "technical_report", label: "Laudo" },
];

interface Props {
  llmChoice: LLMChoice | null;
  onProcessed: (documents: DocumentDetail[]) => void;
}

export function UploadPanel({ llmChoice, onProcessed }: Props) {
  const [docType, setDocType] = useState<DocType | "auto">("auto");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [dragging, setDragging] = useState(false);

  async function run(label: string, task: () => Promise<DocumentDetail[]>) {
    setBusy(label);
    setError(null);
    try {
      onProcessed(await task());
    } catch (cause) {
      setError(cause as ApiError);
    } finally {
      setBusy(null);
    }
  }

  function upload(files: FileList | null) {
    const file = files?.[0];
    if (!file || busy) return;
    if (files.length > 1) {
      setError(new ApiError("Envie um arquivo por vez."));
      return;
    }
    void run(`Extraindo ${file.name}…`, async () => [
      await extractDocument(file, docType, llmChoice),
    ]);
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    upload(event.dataTransfer.files);
  }

  return (
    <section className="panel p-4 sm:p-5" aria-label="Enviar documento">
      <div className="grid gap-4 md:grid-cols-[1fr_auto]">
        <label
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`flex min-h-32 cursor-pointer flex-col items-center justify-center gap-1 rounded-md border-2 border-dashed px-4 py-6 text-center focus-within:border-teal-700 ${
            dragging ? "border-teal-700 bg-teal-50" : "border-stone-300 hover:border-stone-400"
          }`}
        >
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg"
            className="sr-only"
            disabled={busy !== null}
            onChange={(event) => {
              upload(event.target.files);
              event.target.value = "";
            }}
          />
          {busy ? (
            <span role="status" className="flex flex-col items-center gap-1">
              <LoaderCircle className="animate-spin text-teal-800" aria-hidden />
              <span className="font-medium break-all">{busy}</span>
              <span className="text-sm text-stone-600">Isso pode levar alguns minutos com um LLM local.</span>
            </span>
          ) : (
            <>
              <FileUp className="text-teal-800" aria-hidden />
              <span className="font-medium">Arraste um documento ou clique para escolher</span>
              <span className="text-sm text-stone-600">PDF, PNG ou JPG</span>
            </>
          )}
        </label>

        <div className="flex flex-col justify-between gap-4 md:w-56">
          <label className="grid gap-1 text-sm font-medium">
            Tipo de documento
            <select
              className="field font-normal"
              value={docType}
              disabled={busy !== null}
              onChange={(event) => setDocType(event.target.value as DocType | "auto")}
            >
              {TYPES.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            className="btn"
            disabled={busy !== null}
            onClick={() => void run("Processando os 3 exemplos…", loadSamples)}
          >
            <FlaskConical size={16} aria-hidden />
            Carregar 3 exemplos
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-900"
        >
          {error.message}
          {error.documentId !== undefined && (
            <button
              type="button"
              className="btn"
              onClick={() => void run("Abrindo…", async () => [await getDocument(error.documentId!)])}
            >
              Abrir documento existente
            </button>
          )}
        </div>
      )}
    </section>
  );
}
