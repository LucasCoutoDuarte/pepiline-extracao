import type { LLMChoice } from "./types";

const STORAGE_KEY = "structdoc.llm";

/** O sessionStorage é apagado ao fechar a aba, e a chave nunca é gravada no servidor. */
export function loadChoice(): LLMChoice | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "null");
    return saved?.provider ? (saved as LLMChoice) : null;
  } catch {
    return null;
  }
}

export function saveChoice(choice: LLMChoice | null) {
  try {
    if (choice) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(choice));
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Armazenamento bloqueado pelo navegador: a escolha vale até recarregar a página.
  }
}
