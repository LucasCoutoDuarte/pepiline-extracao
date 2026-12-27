import type { ReactNode } from "react";

import type { ProviderId } from "../types";

const Link = ({ href }: { href: string }) => (
  <a
    href={href}
    target="_blank"
    rel="noreferrer"
    className="font-medium text-teal-900 underline underline-offset-2"
  >
    {href.replace("https://", "")}
  </a>
);

const Code = ({ children }: { children: string }) => (
  <code className="rounded bg-stone-100 px-1 py-0.5 font-mono text-xs break-all">{children}</code>
);

const GUIDES: Record<ProviderId, { title: string; steps: ReactNode[] }> = {
  nvidia_nim: {
    title: "Como obter a chave gratuita da NVIDIA",
    steps: [
      <>Crie uma conta em <Link href="https://build.nvidia.com" />.</>,
      <>Abra um modelo Nemotron e clique em <b>Get API Key</b>.</>,
      <>Copie a chave, que começa com <Code>nvapi-</Code>, e cole no campo acima.</>,
      <>Para imagens e PDFs escaneados, use o modelo com visão. O uso gratuito é para desenvolvimento e testes.</>,
    ],
  },
  groq: {
    title: "Como obter a chave gratuita da Groq",
    steps: [
      <>Crie uma conta em <Link href="https://console.groq.com/keys" />.</>,
      <>Clique em <b>Create API Key</b>, copie a chave e cole no campo acima.</>,
      <>O plano gratuito limita as requisições por minuto e por dia.</>,
    ],
  },
  openrouter: {
    title: "Como usar modelos gratuitos do OpenRouter",
    steps: [
      <>Crie uma chave em <Link href="https://openrouter.ai/settings/keys" /> e cole no campo acima.</>,
      <>Escolha um modelo com final <Code>:free</Code> em <Link href="https://openrouter.ai/collections/free-models" />.</>,
      <>Modelos gratuitos têm limite diário e podem sair do ar sem aviso.</>,
    ],
  },
  openai: {
    title: "Como obter a chave da OpenAI",
    steps: [
      <>Crie uma chave em <Link href="https://platform.openai.com/api-keys" />. O uso é pago.</>,
      <>Cole a chave no campo acima e escolha o modelo.</>,
    ],
  },
  ollama: {
    title: "Como iniciar o Ollama",
    steps: [
      <>Instale a partir de <Link href="https://ollama.com/download" />.</>,
      <>Baixe um modelo com visão: <Code>ollama pull qwen3-vl:4b</Code> (3,3 GB). Com pouca memória, use <Code>qwen3-vl:2b</Code> (1,9 GB).</>,
      <>Abra o aplicativo ou execute <Code>ollama serve</Code> e teste a conexão.</>,
    ],
  },
  lm_studio: {
    title: "Como iniciar o LM Studio",
    steps: [
      <>Instale a partir de <Link href="https://lmstudio.ai/download" /> e baixe um modelo.</>,
      <>Na aba <b>Developer</b>, ative <b>Start server</b> (porta 1234).</>,
      <>Informe o nome do modelo como aparece no LM Studio e teste a conexão.</>,
    ],
  },
  custom: {
    title: "Como usar outro servidor",
    steps: [
      <>Informe o endereço de uma API compatível com a da OpenAI. Ele costuma terminar em <Code>/v1</Code>.</>,
      <>Preencha o modelo e, se o servidor exigir, a chave.</>,
    ],
  },
};

export function ProviderGuide({ provider }: { provider: ProviderId }) {
  const { title, steps } = GUIDES[provider];
  return (
    <details className="rounded-md border border-stone-200 px-3 py-2 text-sm">
      <summary className="cursor-pointer font-medium">{title}</summary>
      <ol className="mt-2 list-decimal space-y-1.5 pb-1 pl-5 text-stone-700">
        {steps.map((step, index) => (
          <li key={index}>{step}</li>
        ))}
      </ol>
    </details>
  );
}
