import { Settings2 } from "lucide-react";
import { useEffect, useState } from "react";

import { getHealth, getProviders } from "./api";
import { AiSettings } from "./components/AiSettings";
import { AuditPanel } from "./components/AuditPanel";
import { StatusBadge } from "./components/Badges";
import { DocumentsTable } from "./components/DocumentsTable";
import { UploadPanel } from "./components/UploadPanel";
import { loadChoice, saveChoice } from "./llmChoice";
import type { DocumentDetail, Health, LLMChoice, Providers } from "./types";

type View = "audit" | "documents";

const VIEWS: [View, string][] = [
  ["audit", "Extrair e auditar"],
  ["documents", "Documentos"],
];

export default function App() {
  const [view, setView] = useState<View>("audit");
  const [opened, setOpened] = useState<DocumentDetail[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [health, setHealth] = useState<Health | null | undefined>(undefined);

  const [llmChoice, setLlmChoice] = useState(loadChoice);
  const [providers, setProviders] = useState<Providers | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);

  useEffect(() => {
    void getHealth().then(setHealth);
  }, []);

  async function openSettings() {
    try {
      setProviders(await getProviders());
      setSettingsOpen(true);
    } catch {
      setHealth(null);
    }
  }

  function changeChoice(choice: LLMChoice | null) {
    setLlmChoice(choice);
    saveChoice(choice);
  }

  function show(documents: DocumentDetail[]) {
    setOpened(documents);
    setSelectedId(documents[0]?.id ?? null);
    setView("audit");
  }

  const selected = opened.find((document) => document.id === selectedId);

  return (
    <>
      <header className="bg-teal-950 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-8 gap-y-2 px-4 py-3">
          <h1 className="text-lg font-bold tracking-tight">StructDoc</h1>
          <nav className="flex gap-1">
            {VIEWS.map(([id, label]) => (
              <button
                key={id}
                type="button"
                aria-current={view === id ? "page" : undefined}
                onClick={() => setView(id)}
                className={`rounded-md px-3 py-1.5 text-sm font-medium focus-visible:outline-white ${
                  view === id ? "bg-white/15" : "text-teal-100 hover:bg-white/10"
                }`}
              >
                {label}
              </button>
            ))}
          </nav>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 sm:ml-auto">
            <HealthStatus health={health} choice={llmChoice} />
            <button
              type="button"
              onClick={() => void openSettings()}
              className="flex items-center gap-2 rounded-md border border-white/30 px-3 py-1.5 text-sm font-medium hover:bg-white/10 focus-visible:outline-white"
            >
              <Settings2 size={16} aria-hidden />
              Configurar IA
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-4 px-4 py-5">
        {/* Mantido montado para não perder um envio em andamento ao trocar de tela. */}
        <div className={view === "audit" ? "space-y-4" : "hidden"}>
          <UploadPanel llmChoice={llmChoice} onProcessed={show} />

          {opened.length > 1 && (
            <div className="flex flex-wrap gap-2" role="group" aria-label="Documentos processados">
              {opened.map((document) => (
                <button
                  key={document.id}
                  type="button"
                  aria-pressed={document.id === selectedId}
                  onClick={() => setSelectedId(document.id)}
                  className={`btn ${document.id === selectedId ? "border-teal-900 ring-1 ring-teal-900" : ""}`}
                >
                  {document.file_name}
                  <StatusBadge status={document.status} />
                </button>
              ))}
            </div>
          )}

          {selected ? (
            <AuditPanel key={selected.id} document={selected} />
          ) : (
            <p className="px-4 py-12 text-center text-sm text-stone-600">
              Envie um documento ou carregue os exemplos para ver os campos extraídos e as
              inconsistências.
            </p>
          )}
        </div>

        {view === "documents" && (
          <DocumentsTable
            onOpen={(document) => show([document])}
            onDeleted={(id) => setOpened((current) => current.filter((d) => d.id !== id))}
          />
        )}
      </main>

      {settingsOpen && providers && (
        <AiSettings
          providers={providers}
          choice={llmChoice}
          onChange={changeChoice}
          onClose={() => setSettingsOpen(false)}
        />
      )}
    </>
  );
}

function HealthStatus(props: { health: Health | null | undefined; choice: LLMChoice | null }) {
  const { health, choice } = props;
  if (health === undefined) return null;
  let text: string;
  let color: string;
  if (health === null) [text, color] = ["API fora do ar", "bg-red-400"];
  else if (health.database !== "ok") [text, color] = ["Banco fora do ar", "bg-red-400"];
  else if (choice) [text, color] = [`IA desta aba: ${choice.model}`, "bg-sky-400"];
  else if (!health.llm.configured) [text, color] = ["LLM não configurado: só exemplos", "bg-amber-400"];
  else [text, color] = [`LLM: ${health.llm.model}`, "bg-emerald-400"];
  return (
    <p className="flex items-center gap-2 text-sm text-teal-50">
      <span className={`size-2 rounded-full ${color}`} aria-hidden />
      {text}
    </p>
  );
}
