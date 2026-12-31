# ArogyaOne: Model provider

Companion to [architecture.md](architecture.md). Checked on 29 December 2026. Terms and model lists change, so re-check before real use.

## Decision

Chosen on 2026-12-29: **Sarvam for the demo, Claude on Amazon Bedrock as the fallback.**

| Stage | Use | Condition |
|---|---|---|
| Demo, made-up data only | **Sarvam 105B** | Turn the training opt-out on |
| Real patient data | Sarvam, **only with written confirmation** of India processing and no training | Otherwise Claude through Amazon Bedrock's India profile |
| Either stage | Stop using NVIDIA and Groq for anything real | |

Why Sarvam first: it says processing is in India, it covers Hindi and Marathi, it works with the OpenAI client the code already uses, it documents JSON schema output, and it is cheap. Its answer quality for this app is untested.

## Where each option processes data

| Option | Where | Health data and production | Fit |
|---|---|---|---|
| NVIDIA hosted API (current, main) | Not stated | **Both forbidden** under the trial terms. Inputs may be used to improve NVIDIA's models | Testing with made-up data only |
| Groq (current, fallback) | Data stored in the United States; no India region mentioned | Terms not checked. Nothing retained by default | Not for real data |
| Sarvam | "In India, for Indian customers", but its privacy policy also allows transfers to the US and EU | Self-serve default is **opt-in to training**; its document product says it never trains | Recommended, with the conditions above |
| Claude on Amazon Bedrock | India profile routes only between Mumbai and Hyderabad. Haiku 4.5, Haiku 5.5 and Sonnet 5 have it; Sonnet 5.5 does not | Retention terms not checked | Fallback. Needs an AWS account and a code change |
| OpenAI | India processing for one model, `gpt-6-luna` | Eligibility through sales | Hard to get for a student project |
| Google Gemini | Mumbai for some models | Outside the US and EU needs reserved throughput | Too costly to set up |

## Price per million tokens

| Model | Input | Output | Note |
|---|---|---|---|
| Sarvam 105B | ₹10 | ₹25 | Introductory until the end of 2026; check the price before use |
| Claude Haiku 5.5 | $0.10 | $0.50 | Anthropic's list price for prompts up to 100,000 tokens; the India profile adds about 10%, and Bedrock sets its own prices |
| Claude Haiku 4.5 | $1 | $5 | Same note |
| Claude Sonnet 5 | $2 | $10 | Same note |

## Usage rules that affect the product

Both recommended providers restrict what this app does.

- **Sarvam** bans tailored legal, medical or financial advice without a suitably qualified professional involved, and requires human oversight.
- **Anthropic** requires a qualified person to review AI recommendations on legal, insurance or medical matters, including preparing documents someone will file, and requires telling the user that AI was used.

The app is now an AI agent with no hand-checked guides, so **all of its rights, insurance and next-step answers are model advice**, grounded in quoted sources. Before real users, either bring in a qualified reviewer (a lawyer or legal aid group) or limit the model to general explanation. Whether filling a lawyer-reviewed template is enough needs a lawyer or the provider to confirm.

## Search models

The current embedding and reranking calls also use NVIDIA's trial service and must move.

- **Embeddings:** Sarvam offers EmbeddingGemma 2 (768 numbers; the database column is sized for 1024). Change the size during build step 1 and test retrieval. On Bedrock, Titan Text Embeddings V2 runs in Mumbai.
- **Reranking:** Sarvam has none, and Cohere Rerank on Bedrock is not offered in Mumbai. Drop reranking for the demo.

## What this changes in the code (not done)

1. Make the model address, key and name settings, replacing the NVIDIA and Groq pair. Sarvam documents tool calling at `https://api.sarvam.ai/v1/chat/completions` ([chat API](https://docs.sarvam.ai/api-reference/chat/chat-completions)). That page lists an `api-subscription-key` header as required and does not mention the OpenAI client, so test a tool call before building on it.
2. Replace the embedding call and resize the vector column.
3. Remove the reranker step.
4. Remove names, phone and policy numbers before any model call.

## Test before committing

Twenty made-up cases in English, Hindi and Marathi: does it call the right tools, quote the right passage, read the right policy fields, and return valid JSON? Run the same set on Claude Haiku 5.5 and compare.

## Ask Sarvam in writing

- Is all API processing and storage in India for our account?
- With training opted out, is any input used for training?
- How long are inputs kept, and can retention be zero?
- Do your terms allow this app with its current design?

## Sources

- [NVIDIA API trial terms](https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf), sections 1.2, 2.6, 3.3, 4.3
- [Groq: your data](https://console.groq.com/docs/your-data)
- Sarvam: [trust center](https://www.sarvam.ai/trust-center), [privacy policy](https://www.sarvam.ai/privacy-policy), [terms](https://www.sarvam.ai/terms-of-service), [chat API](https://docs.sarvam.ai/api-reference-docs/chat/chat-completions), [pricing](https://docs.sarvam.ai/api-reference-docs/pricing)
- AWS model cards: [Haiku 5.5](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.md), [Sonnet 5](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5.md), [Titan embeddings](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-titan-text-embeddings-v2.md)
- Anthropic: [pricing](https://platform.claude.com/docs/en/about-claude/pricing), [usage policy](https://www.anthropic.com/legal/aup)
- [OpenAI data residency](https://developers.openai.com/api/docs/guides/data-residency)
- [Google Vertex AI data residency](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/data-residency)

I am made by Anthropic, so check the Claude comparison yourself with that in mind.
