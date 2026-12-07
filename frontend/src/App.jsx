import { useEffect, useState } from 'react'

// Phase 0 placeholder screen: calls the backend health endpoint to prove the two halves talk.
// Real screens (login, catalogue, requisition, approvals, invoices, AI-A, AI-B) arrive in Phase 8.
export default function App() {
  const [health, setHealth] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetch('/api/v1/health')
      .then((r) => r.json())
      .then(setHealth)
      .catch((e) => setError(String(e)))
  }, [])

  return (
    <main style={{ fontFamily: 'system-ui, sans-serif', padding: '2rem', maxWidth: 640 }}>
      <h1>ProcureHub</h1>
      <p>B2B Procurement Portal — scaffold (Phase 0).</p>
      <h2>Backend health</h2>
      {error && <pre style={{ color: 'crimson' }}>{error}</pre>}
      {health ? (
        <pre>{JSON.stringify(health, null, 2)}</pre>
      ) : (
        !error && <p>Checking…</p>
      )}
    </main>
  )
}
