# ProcureHub Presentation Handoff

## 30-second pitch

ProcureHub is an organization-isolated B2B procurement portal where the AI understands intent but
plain Python and PostgreSQL calculate prices, tax, budgets, approval routes, and invoice matches.

## What is complete

- Python 3.12 FastAPI backend with PostgreSQL 16 + pgvector
- JWT login, roles, organization isolation, pagination, and standard errors
- Contract catalogue with volume tiers and Meridian/Zenith isolation
- Requisitions, budget checks, approval routing, POs, receipts, and invoices
- 18% GST, 1% three-way match tolerance, and 2026.2 approval matrix
- AI-A buying assistant with deterministic offline fallback
- AI-B policy RAG with filter-first retrieval and grounded citations
- AI interaction logging, PII masking, rate limiting, and audit rows
- React 19 login, catalogue, requisition, approval, order, invoice, and AI screens
- Architecture, safety, scaling, demo, and AI evidence documentation

## Verified status

- Backend: **113 pytest tests passed**
- Ruff: **all checks passed**
- Frontend: **Vite production build passed**
- Dependency audit: **no known vulnerabilities found**
- Git: **pushed to `origin/build/procurehub`**

## Demo accounts

Password: `Demo@1234`

- Rohan Mehta: Buyer, Meridian
- Suresh Menon: Department head
- Kavita Rao: Finance controller
- Anand Kulkarni: Buyer, Zenith

## Five-minute demo

1. Open the catalogue as Rohan and show Meridian's VL-14 tier.
2. Create 20 laptops, monitors, docks, and chairs. Highlight `₹15,06,000`.
3. Show the route: Department head, then Finance controller.
4. Approve as Suresh, then Kavita, and show PO creation.
5. Open AI-A and ask for a 20-seat Pune centre with a ₹16 lakh budget.
6. Open AI-B and ask who approves ₹15 lakh. Highlight HIGH confidence and version 2026.2.
7. Ask AI-B about letter-of-credit payment and show not-found with follow-up.
8. Sign in as Anand and show Zenith Net 45 terms and the isolated VL-14 price.

## Presenter lines

- "The model never makes a number; code does."
- "The company filter runs before vector search, so another company's chunks never enter the candidate set."
- "AI off or unavailable; the core procurement journey remains available."
- "Prices, GST, budgets, approvals, and invoice matching are server-side rules."
- "Every important event is linked through an audit trail and request ID."

## Honest limits

- AI-C agents are not implemented.
- Redis and background reminder jobs are planned but not deployed.
- Docker final-gate execution was not available in this local environment.
- The offline demo uses deterministic mock LLM and embedding providers.
