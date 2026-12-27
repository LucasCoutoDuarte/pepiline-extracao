# Como configurar a IA do StructDoc

O StructDoc funciona com serviços na nuvem e com modelos no seu computador. Este guia mostra como
configurar cada opção sem custo.

| Opção | Onde roda | Chave | Lê imagens | Indicada para |
| --- | --- | --- | --- | --- |
| [NVIDIA NIM](#1-nvidia-nim-nemotron) | nuvem | sim, gratuita | sim | começar rápido, inclusive com documentos escaneados |
| [Groq](#2-groq) | nuvem | sim, gratuita | depende do modelo | respostas rápidas em PDFs com texto |
| [OpenRouter](#3-openrouter) | nuvem | sim, gratuita | depende do modelo | experimentar vários modelos |
| [Ollama](#4-ollama) | seu computador | não | depende do modelo | documentos sigilosos |
| [LM Studio](#5-lm-studio) | seu computador | não | depende do modelo | quem prefere uma interface gráfica |

> **Privacidade:** nas opções de nuvem, o conteúdo do documento é enviado ao provedor. Serviços
> gratuitos podem registrar ou reutilizar os dados; leia os termos. Para documentos sigilosos, use
> uma opção local.

## Duas formas de configurar

**Pela interface.** Clique em **Configurar IA**, escolha o provedor, cole a chave e use **Testar
Conexão**. A chave fica só naquela aba do navegador, é enviada a cada extração em um cabeçalho e não é
gravada no servidor. Ao fechar a aba, ela é apagada.

**Pelo servidor.** Edite `backend/.env` (criado a partir de `.env.example`), descomente **um** bloco e
aplique:

```bash
docker compose up -d
```

A configuração vale para todos que usam aquele servidor. A escolha feita na interface tem prioridade
sobre ela no envio de documentos. O botão **Carregar 3 exemplos** usa sempre a do servidor.

Nunca coloque uma chave real em `.env.example` nem em outro arquivo versionado.

---

## 1. NVIDIA NIM (Nemotron)

Gratuito para prototipagem.

1. Crie uma conta em [build.nvidia.com](https://build.nvidia.com).
2. Abra a página de um modelo Nemotron e clique em **Get API Key**.
3. Copie a chave. Ela começa com `nvapi-`.
4. Configure `backend/.env`:

   ```dotenv
   LLM_PROVIDER=nvidia_nim
   LLM_BASE_URL=https://integrate.api.nvidia.com/v1
   LLM_API_KEY=<SUA_CHAVE_AQUI>
   LLM_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b
   ```

| Modelo | Use para |
| --- | --- |
| `nvidia/nemotron-3.5-super-vl-120b-a12b` | PDFs escaneados, fotos e texto |
| `nvidia/nemotron-3.5-lightning-30b-a3b` | PDFs com texto selecionável, com resposta mais rápida |

Valide a chave:

```bash
curl https://integrate.api.nvidia.com/v1/chat/completions \
  -H "Authorization: Bearer <SUA_CHAVE_AQUI>" \
  -H "Content-Type: application/json" \
  -d '{"model": "nvidia/nemotron-3.5-lightning-30b-a3b", "messages": [{"role": "user", "content": "Responda: ok"}], "max_tokens": 50}'
```

**Uso permitido:** o acesso gratuito é para desenvolvimento, testes e avaliação. O uso em produção
exige uma licença; veja a [FAQ do NIM](https://forums.developer.nvidia.com/t/nvidia-nim-faq/300317). O
limite de requisições varia por modelo e aparece na sua conta.

## 2. Groq

Plano gratuito com limites.

1. Entre em [console.groq.com/keys](https://console.groq.com/keys).
2. Clique em **Create API Key** e copie a chave.
3. Configure `backend/.env`:

   ```dotenv
   LLM_PROVIDER=groq
   LLM_BASE_URL=https://api.groq.com/openai/v1
   LLM_API_KEY=<SUA_CHAVE_AQUI>
   LLM_MODEL=openai/gpt-oss-20b
   ```

O `openai/gpt-oss-20b` lê só texto. Para imagens, veja os modelos com visão na
[documentação da Groq](https://console.groq.com/docs/vision), como o `qwen/qwen3.8-27b`.

> **Atenção aos limites:** há um máximo de requisições por minuto (RPM) e por dia (RPD) e de tokens
> por minuto (TPM). Cada documento usa de 1 a 2 chamadas, e mais quando há correções. Consulte os
> [valores atuais](https://console.groq.com/docs/rate-limits) e os da sua conta.

Valide a chave:

```bash
curl https://api.groq.com/openai/v1/models -H "Authorization: Bearer <SUA_CHAVE_AQUI>"
```

## 3. OpenRouter

Dá acesso a modelos de vários fornecedores. Os que terminam em `:free` não têm custo.

1. Crie uma chave em [openrouter.ai/settings/keys](https://openrouter.ai/settings/keys).
2. Escolha um modelo na [lista de gratuitos](https://openrouter.ai/collections/free-models).
3. Configure `backend/.env`:

   ```dotenv
   LLM_PROVIDER=openrouter
   LLM_BASE_URL=https://openrouter.ai/api/v1
   LLM_API_KEY=<SUA_CHAVE_AQUI>
   LLM_MODEL=nvidia/nemotron-3.5-super-vl:free
   ```

Mantenha o final `:free`: sem ele, a versão paga do modelo é usada. A lista de gratuitos muda com
frequência. Se um modelo sair do ar, escolha outro.

Em dezembro de 2026, o limite dos modelos gratuitos era de 20 requisições por minuto e 50 por dia,
subindo para 1.000 por dia em contas que já compraram US$ 10 em créditos. Confira os
[valores atuais](https://openrouter.ai/pricing).

Valide a chave:

```bash
curl https://openrouter.ai/api/v1/key -H "Authorization: Bearer <SUA_CHAVE_AQUI>"
```

## 4. Ollama

Gratuito, sem chave e sem enviar documentos para fora do computador.

1. Instale:
   - **Windows e macOS:** baixe em [ollama.com/download](https://ollama.com/download).
   - **Linux:**

     ```bash
     curl -fsSL https://ollama.com/install.sh | sh
     ```

2. Baixe um modelo:

   | Comando | Download | Lê imagens |
   | --- | --- | --- |
   | `ollama pull qwen3-vl:2b` | 1,9 GB | sim |
   | `ollama pull qwen3-vl:4b` | 3,3 GB | sim |
   | `ollama pull qwen3:4b` | veja a [página](https://ollama.com/library/qwen3) | não |

   O modelo precisa de memória livre maior que o tamanho do download. Modelos maiores costumam errar
   menos.

3. Configure `backend/.env`:

   ```dotenv
   LLM_PROVIDER=ollama
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_MODEL=qwen3-vl:4b
   ```

4. Teste:

   ```bash
   curl http://localhost:11434/v1/models
   ```

**Com Docker:** use a mesma URL. O `docker-compose.yml` faz o backend trocar `localhost` por
`host.docker.internal`; escrever `http://host.docker.internal:11434/v1` também funciona. No Linux, o
Ollama só aceita conexões da própria máquina por padrão. Para o container alcançá-lo, inicie-o com:

```bash
OLLAMA_HOST=0.0.0.0 ollama serve
```

Isso também o expõe à sua rede local; use um firewall se ela não for confiável.

**Documentos longos:** o Ollama pode cortar o texto que passa do contexto configurado, sem avisar. Se
faltarem dados do fim do documento, aumente o contexto antes de iniciar o servidor, por exemplo com
`OLLAMA_CONTEXT_LENGTH=16384`. Isso consome mais memória.

## 5. LM Studio

Gratuito, com interface gráfica.

1. Instale a partir de [lmstudio.ai/download](https://lmstudio.ai/download).
2. Na busca, baixe um modelo em formato GGUF, como o `qwen/qwen3-vl-4b`, que lê imagens.
3. Na aba **Developer**, ative **Start server**. A porta padrão é `1234`.
4. Configure `backend/.env`:

   ```dotenv
   LLM_PROVIDER=lm_studio
   LLM_BASE_URL=http://localhost:1234/v1
   LLM_MODEL=qwen/qwen3-vl-4b
   ```

5. Teste e confira o nome exato do modelo:

   ```bash
   curl http://localhost:1234/v1/models
   ```

**Com Docker:** use a mesma URL. No Linux, ative também **Serve on Local Network** nas configurações
do servidor.

---

## Outra API compatível

Para qualquer servidor compatível com a API da OpenAI, use `LLM_PROVIDER=custom` e informe
`LLM_BASE_URL` e `LLM_MODEL`. Preencha `LLM_API_KEY` se ele exigir.

Se o modelo não lê imagens e não está na lista de sugestões da interface, defina
`LLM_SUPPORTS_VISION=false`. Alguns servidores ignoram a imagem em silêncio, e o modelo inventaria os
dados.

## Como o StructDoc lida com as diferenças

- **Formato da resposta:** ele pede JSON com schema (`json_schema`). Se o provedor recusar, tenta
  `json_object` e, por último, extrai o JSON do texto. A validação com Pydantic é igual nos três casos,
  com até 2 novas tentativas.
- **Limite de uso (429):** repete a chamada até 2 vezes, respeitando o `Retry-After`. Se a espera
  pedida passar de 10 segundos, devolve o erro com o tempo indicado.
- **Chave do servidor:** só é enviada ao endereço configurado no servidor, nunca a outra Base URL
  informada na interface.

## Mensagens de erro

| Mensagem | O que fazer |
| --- | --- |
| "recusou a chave de API" | Copie a chave de novo e veja se ela está ativa e tem acesso ao modelo |
| "Limite de uso ... atingido" | Aguarde, ou troque de modelo ou provedor |
| "Sem conexão com Ollama" ou "LM Studio" | Inicie o servidor local. Com Docker no Linux, veja a seção do provedor |
| "não encontrou o modelo" ou "não foi encontrado" | Corrija o nome ou baixe o modelo |
| "não suporta visão" ou "recusou a imagem" | Escolha um modelo que leia imagens |
| "não produziu um JSON válido" | Use um modelo maior |
| "demorou demais para responder" | Use um modelo menor ou aumente `LLM_TIMEOUT_SECONDS` |
