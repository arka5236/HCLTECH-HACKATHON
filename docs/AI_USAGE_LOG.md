# AI usage log

The offline demo uses `MockLlm` and `MockEmbedder`, requiring no API key.

AI-A uses the model for intent routing, need extraction, and item reasons. Catalogue lookup and all
money/budget calculations remain in plain Python and PostgreSQL.

AI-B uses the model only to generate a grounded answer from retrieved Markdown chunks. Retrieval
filters organization, audience, approval status, and effective/expiry dates before cosine ranking.

The real provider path is a stdlib OpenAI-compatible HTTP client with timeout and one retry. Prompt
and response text are PII-masked before AI interaction/audit storage.
