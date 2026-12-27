import { CircleCheck, CircleX, LoaderCircle, PlugZap, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { testConnection } from "../api";
import type { ConnectionTest, LLMChoice, Provider, ProviderId, Providers } from "../types";
import { ProviderGuide } from "./ProviderGuide";

type Kind = "external" | "local";

const KINDS: [Kind, string, string][] = [
  ["external", "API Externa (Nuvem)", "O documento é enviado ao provedor escolhido."],
  ["local", "IA Local (Offline)", "O documento não sai do seu computador."],
];

const DEFAULT_PROVIDER: Record<Kind, ProviderId> = { external: "nvidia_nim", local: "ollama" };

interface Props {
  providers: Providers;
  choice: LLMChoice | null;
  onChange: (choice: LLMChoice | null) => void;
  onClose: () => void;
}

export function AiSettings({ providers, choice, onChange, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { active } = providers;
  const find = (id: ProviderId) => providers.providers.find((provider) => provider.id === id)!;

  const [draft, setDraft] = useState<LLMChoice>(
    choice ??
      (active.configured
        ? {
            provider: active.provider,
            base_url: active.base_url ?? "",
            model: active.model ?? "",
            api_key: "",
          }
        : fromPreset(find(DEFAULT_PROVIDER.external))),
  );
  const preset = find(draft.provider);
  const [kind, setKind] = useState<Kind>(
    preset.kind === "local" || (preset.kind === "custom" && isLocalUrl(draft.base_url))
      ? "local"
      : "external",
  );
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<ConnectionTest | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => dialog.current?.showModal(), []);

  const usesServerKey = providers.api_key_configured && draft.base_url === active.base_url;

  function update(changes: Partial<LLMChoice>) {
    setDraft((current) => ({ ...current, ...changes }));
    setResult(null);
    setError(null);
  }

  // A chave é descartada na troca, para não ser enviada a outro provedor.
  function selectProvider(id: ProviderId) {
    update(choice?.provider === id ? choice : fromPreset(find(id)));
  }

  function selectKind(next: Kind) {
    setKind(next);
    selectProvider(DEFAULT_PROVIDER[next]);
  }

  /** Dados prontos para uso, ou null se algo precisar de correção. */
  function validDraft(): LLMChoice | null {
    const values = {
      provider: draft.provider,
      base_url: draft.base_url.trim(),
      model: draft.model.trim(),
      api_key: draft.api_key.trim(),
    };
    let problem: string | null = null;
    if (!/^https?:\/\/./.test(values.base_url)) problem = "Informe uma Base URL com http:// ou https://.";
    else if (!values.model) problem = "Informe o modelo.";
    else if (/[^\x21-\x7e]/.test(values.api_key)) problem = "A chave contém espaços ou caracteres inválidos.";
    else if (preset.requires_api_key && !values.api_key && !usesServerKey)
      problem = `Informe a chave de API do provedor ${preset.label}.`;
    setError(problem);
    return problem ? null : values;
  }

  async function test() {
    const values = validDraft();
    if (!values) return;
    setTesting(true);
    setResult(null);
    try {
      setResult(await testConnection(values));
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setTesting(false);
    }
  }

  function save(event: FormEvent) {
    event.preventDefault();
    const values = validDraft();
    if (!values) return;
    onChange(values);
    onClose();
  }

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="ai-settings-title"
      className="m-0 ml-auto h-dvh max-h-none w-full max-w-md bg-white text-stone-900 shadow-xl backdrop:bg-stone-950/50"
    >
      <form onSubmit={save} noValidate className="flex min-h-full flex-col">
        <header className="flex items-center justify-between border-b border-stone-200 px-5 py-4">
          <h2 id="ai-settings-title" className="text-lg font-semibold">
            Configurar IA
          </h2>
          <button
            type="button"
            className="rounded p-1.5 hover:bg-stone-100"
            aria-label="Fechar"
            onClick={onClose}
          >
            <X size={20} aria-hidden />
          </button>
        </header>

        <fieldset disabled={testing} className="flex-1 space-y-5 px-5 py-5">
          <div className="grid gap-2" role="radiogroup" aria-label="Onde a IA é executada">
            {KINDS.map(([id, label, description]) => (
              <label
                key={id}
                className={`flex cursor-pointer gap-3 rounded-md border px-3 py-2.5 text-sm ${
                  kind === id ? "border-teal-900 bg-teal-50" : "border-stone-300 hover:bg-stone-50"
                }`}
              >
                <input
                  type="radio"
                  name="kind"
                  className="mt-0.5 accent-teal-900"
                  checked={kind === id}
                  onChange={() => selectKind(id)}
                />
                <span>
                  <span className="block font-medium">{label}</span>
                  <span className="text-stone-600">{description}</span>
                </span>
              </label>
            ))}
          </div>

          <label className="grid gap-1 text-sm font-medium">
            Provedor
            <select
              className="field font-normal"
              value={draft.provider}
              onChange={(event) => selectProvider(event.target.value as ProviderId)}
            >
              {providers.providers
                .filter((provider) => provider.kind === kind || provider.kind === "custom")
                .map((provider) => (
                  <option key={provider.id} value={provider.id}>
                    {provider.label}
                  </option>
                ))}
            </select>
          </label>

          <label className="grid gap-1 text-sm font-medium">
            Base URL
            <input
              type="url"
              className="field font-normal"
              placeholder="https://servidor.com/v1"
              value={draft.base_url}
              onChange={(event) => update({ base_url: event.target.value })}
            />
          </label>

          <div className="grid gap-2 text-sm">
            <label className="grid gap-1 font-medium">
              Modelo
              <input
                className="field font-normal"
                autoComplete="off"
                spellCheck={false}
                value={draft.model}
                onChange={(event) => update({ model: event.target.value })}
              />
            </label>
            {preset.models.length > 0 && (
              <ul className="space-y-1" aria-label="Modelos sugeridos">
                {preset.models.map((model) => (
                  <li key={model.id}>
                    <button
                      type="button"
                      aria-pressed={draft.model === model.id}
                      onClick={() => update({ model: model.id })}
                      className={`flex w-full items-center justify-between gap-3 rounded px-2 py-1.5 text-left ${
                        draft.model === model.id ? "bg-teal-50 text-teal-950" : "hover:bg-stone-100"
                      }`}
                    >
                      <span className="break-all">{model.id}</span>
                      <span className="shrink-0 text-xs text-stone-600">
                        {model.supports_vision ? "texto e imagem" : "só texto"}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="grid gap-1 text-sm">
            <label className="grid gap-1 font-medium">
              Chave de API{!preset.requires_api_key && " (opcional)"}
              <input
                type="password"
                className="field font-normal"
                autoComplete="off"
                spellCheck={false}
                placeholder={usesServerKey ? "Usando a chave do servidor" : ""}
                aria-describedby="api-key-note"
                value={draft.api_key}
                onChange={(event) => update({ api_key: event.target.value })}
              />
            </label>
            <p id="api-key-note" className="text-stone-600">
              Fica só nesta aba do navegador e é apagada quando você a fecha.
            </p>
          </div>

          <div className="space-y-2">
            <button type="button" className="btn w-full" onClick={() => void test()}>
              {testing ? (
                <LoaderCircle size={16} className="animate-spin" aria-hidden />
              ) : (
                <PlugZap size={16} aria-hidden />
              )}
              {testing ? "Testando…" : "Testar Conexão"}
            </button>
            <div aria-live="polite" className="text-sm">
              {result?.ok && (
                <p className="flex gap-2 rounded-md bg-emerald-50 px-3 py-2 text-emerald-950">
                  <CircleCheck size={18} className="shrink-0 text-emerald-700" aria-hidden />
                  Conectado em {result.latency_ms.toLocaleString("pt-BR")} ms
                </p>
              )}
              {(error || result?.error) && (
                <p className="flex gap-2 rounded-md bg-red-50 px-3 py-2 break-words text-red-900">
                  <CircleX size={18} className="shrink-0 text-red-700" aria-hidden />
                  <span className="min-w-0">
                    {error ?? result?.error}
                    {result && ` (${result.latency_ms.toLocaleString("pt-BR")} ms)`}
                  </span>
                </p>
              )}
            </div>
          </div>

          <ProviderGuide key={draft.provider} provider={draft.provider} />
        </fieldset>

        <footer className="sticky bottom-0 flex flex-wrap justify-end gap-2 border-t border-stone-200 bg-white px-5 py-4">
          {choice && (
            <button
              type="button"
              className="btn mr-auto"
              onClick={() => {
                onChange(null);
                onClose();
              }}
            >
              Usar a do servidor
            </button>
          )}
          <button type="submit" className="btn btn-primary" disabled={testing}>
            Salvar
          </button>
        </footer>
      </form>
    </dialog>
  );
}

function fromPreset(provider: Provider): LLMChoice {
  return {
    provider: provider.id,
    base_url: provider.base_url ?? "",
    model: provider.models[0]?.id ?? "",
    api_key: "",
  };
}

const isLocalUrl = (url: string) => /^https?:\/\/(localhost|127\.0\.0\.1|host\.docker\.internal)\b/.test(url);
