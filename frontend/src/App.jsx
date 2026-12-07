import { useEffect, useState } from 'react'

const fmt = (value) => {
  if (value == null || value === '') return '-'
  const [whole, fraction] = String(value).split('.')
  const last3 = whole.slice(-3)
  const other = whole.slice(0, -3)
  const grouped = other ? `${other.replace(/\B(?=(\d{2})+(?!\d))/g, ',')},${last3}` : last3
  return `₹${grouped}${fraction ? `.${fraction}` : ''}`
}

async function api(path, token, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(`${body.message || 'Request failed'}${body.requestId ? ` (${body.requestId})` : ''}`)
  }
  return body
}

function Login({ onLogin }) {
  const [email, setEmail] = useState('rohan.mehta@meridian-ind.example')
  const [password, setPassword] = useState('Demo@1234')
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setError('')
    try {
      const body = await api('/api/v1/auth/login', null, {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      })
      onLogin(body)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <main className="login">
      <form className="card login-card" onSubmit={submit}>
        <p className="eyebrow">ProcureHub</p>
        <h1>Sign in</h1>
        <label>Email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
        {error && <p className="error">{error}</p>}
        <button type="submit">Continue</button>
      </form>
    </main>
  )
}

function Catalogue({ token }) {
  const [qty, setQty] = useState(20)
  const [items, setItems] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    setError('')
    api(`/api/v1/catalogue?qty=${qty}&page=1&pageSize=50`, token)
      .then((body) => setItems(body.items))
      .catch((err) => setError(err.message))
  }, [qty, token])

  return (
    <section>
      <div className="section-head"><div><p className="eyebrow">Contract catalogue</p><h2>Products</h2></div>
        <label className="inline">Quantity<input type="number" min="1" value={qty} onChange={(e) => setQty(Math.max(1, Number(e.target.value)))} /></label>
      </div>
      {error && <p className="error">{error}</p>}
      <div className="grid">
        {items.map((item) => (
          <article className="card product" key={item.sku}>
            <div className="product-top"><span className="sku">{item.sku}</span>{item.expiringSoon && <span className="warning">Expiring soon</span>}</div>
            <h3>{item.name}</h3>
            <p>{item.category}</p>
            <strong>{fmt(item.unitPrice ?? item.listPrice)}</strong>
            <small>{item.onContract ? 'On contract' : 'Off contract'} · Stock {item.stock}</small>
          </article>
        ))}
      </div>
    </section>
  )
}

function Requisitions({ token, user }) {
  const [items, setItems] = useState([])
  const [sku, setSku] = useState('VL-14')
  const [quantity, setQuantity] = useState(20)
  const [costCenter, setCostCenter] = useState(1)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  async function load() {
    try {
      setItems((await api('/api/v1/requisitions?page=1&pageSize=50', token)).items)
    } catch (err) {
      setError(err.message)
    }
  }

  useEffect(() => { load() }, [token])

  async function create(event) {
    event.preventDefault()
    setError('')
    setMessage('')
    try {
      const draft = await api('/api/v1/requisitions', token, {
        method: 'POST',
        body: JSON.stringify({ costCenterId: costCenter, lines: [{ sku, quantity }], deliveryLocation: 'Pune', justification: 'Demo requisition' }),
      })
      const submitted = await api(`/api/v1/requisitions/${draft.id}/submit`, token, { method: 'POST' })
      setMessage(submitted.message)
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <section>
      <div className="section-head"><div><p className="eyebrow">Procurement</p><h2>Requisitions</h2></div></div>
      {user.role === 'Buyer' && (
        <form className="card form-row" onSubmit={create}>
          <label>SKU<input value={sku} onChange={(e) => setSku(e.target.value.toUpperCase())} /></label>
          <label>Quantity<input type="number" min="1" value={quantity} onChange={(e) => setQuantity(Number(e.target.value))} /></label>
          <label>Cost centre ID<input type="number" min="1" value={costCenter} onChange={(e) => setCostCenter(Number(e.target.value))} /></label>
          <button type="submit">Create & submit</button>
        </form>
      )}
      {message && <p className="success">{message}</p>}
      {error && <p className="error">{error}</p>}
      <div className="table-wrap"><table><thead><tr><th>Request</th><th>Status</th><th>Subtotal</th><th>GST</th><th>Total</th></tr></thead>
        <tbody>{items.map((r) => <tr key={r.id}><td>{r.reqNo}</td><td><span className="status">{r.status}</span></td><td>{fmt(r.subtotal)}</td><td>{fmt(r.gst)}</td><td>{fmt(r.total)}</td></tr>)}</tbody>
      </table></div>
    </section>
  )
}

function Approvals({ token }) {
  const [steps, setSteps] = useState([])
  const [error, setError] = useState('')
  async function load() {
    try { setSteps(await api('/api/v1/approvals', token)) } catch (err) { setError(err.message) }
  }
  useEffect(() => { load() }, [token])
  async function decide(step, decision) {
    const comment = decision === 'Reject' ? window.prompt('Reason for rejection') : 'Approved in ProcureHub'
    if (decision === 'Reject' && !comment) return
    try {
      await api(`/api/v1/approvals/${step.id}/decide`, token, { method: 'POST', body: JSON.stringify({ decision, comment }) })
      await load()
    } catch (err) { setError(err.message) }
  }
  return (
    <section><p className="eyebrow">Approval queue</p><h2>Pending approvals</h2>{error && <p className="error">{error}</p>}
      <div className="grid">{steps.map((step) => <article className="card" key={step.id}>
        <h3>{step.reqNo}</h3><p>{step.requiredLevel}</p><strong>{fmt(step.subtotal)}</strong>
        <div className="actions"><button onClick={() => decide(step, 'Approve')}>Approve</button><button className="secondary" onClick={() => decide(step, 'Reject')}>Reject</button></div>
      </article>)}</div>{steps.length === 0 && <p>No approval steps waiting.</p>}
    </section>
  )
}

function Orders({ token }) {
  const [pos, setPos] = useState([])
  const [invoices, setInvoices] = useState([])
  const [error, setError] = useState('')
  useEffect(() => {
    Promise.all([
      api('/api/v1/purchase-orders?page=1&pageSize=50', token),
      api('/api/v1/invoices?page=1&pageSize=50', token),
    ]).then(([p, i]) => { setPos(p.items); setInvoices(i.items) }).catch((err) => setError(err.message))
  }, [token])
  return (
    <section><p className="eyebrow">Orders & finance</p><h2>Purchase orders</h2>{error && <p className="error">{error}</p>}
      <div className="table-wrap"><table><thead><tr><th>PO</th><th>Status</th><th>Subtotal</th><th>Total</th></tr></thead>
        <tbody>{pos.map((p) => <tr key={p.id}><td>{p.poNo}</td><td>{p.status}</td><td>{fmt(p.subtotal)}</td><td>{fmt(p.total)}</td></tr>)}</tbody>
      </table></div>
      <h2>Invoices</h2>
      <div className="table-wrap"><table><thead><tr><th>Invoice</th><th>Status</th><th>Amount</th><th>Due</th></tr></thead>
        <tbody>{invoices.map((i) => <tr key={i.id}><td>{i.invoiceNo}</td><td>{i.status}</td><td>{fmt(i.amount)}</td><td>{i.dueDate}</td></tr>)}</tbody>
      </table></div>
    </section>
  )
}

function AiAssistant({ token }) {
  const [mode, setMode] = useState('assistant')
  const [query, setQuery] = useState('Set up a 20-seat Pune centre with a budget of ₹16 lakh')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  async function ask(event) {
    event.preventDefault()
    setError('')
    try {
      setResult(await api(`/api/v1/ai/${mode}`, token, {
        method: 'POST',
        body: JSON.stringify(mode === 'assistant' ? { query } : { question: query }),
      }))
    } catch (err) { setError(err.message) }
  }
  return (
    <section><p className="eyebrow">AI assistants</p><h2>Ask ProcureHub</h2>
      <div className="segmented"><button className={mode === 'assistant' ? 'active' : ''} onClick={() => setMode('assistant')}>Buying</button><button className={mode === 'policy' ? 'active' : ''} onClick={() => setMode('policy')}>Policy</button></div>
      <form className="card ask" onSubmit={ask}><label>Question<input value={query} onChange={(e) => setQuery(e.target.value)} /></label><button type="submit">Ask</button></form>
      {error && <p className="error">{error}</p>}
      {result && <article className="card result">{mode === 'policy' ? <><h3>{result.answer}</h3><p>Confidence: {result.confidence}</p>{result.sources?.map((s, index) => <small key={index}>{s.document} — {s.section} ({s.version})</small>)}</> : <><h3>{result.message}</h3><p>Subtotal {fmt(result.orderSubtotal)} · GST {fmt(result.gst)} · Total {fmt(result.orderTotal)}</p>{result.items?.map((item) => <p key={item.sku}>{item.quantity} × {item.name}: {fmt(item.lineTotal)}</p>)}</>}</article>}
    </section>
  )
}

export default function App() {
  const [session, setSession] = useState(() => {
    const saved = localStorage.getItem('procurehub-session')
    return saved ? JSON.parse(saved) : null
  })
  const [tab, setTab] = useState('catalogue')

  function login(body) {
    localStorage.setItem('procurehub-session', JSON.stringify(body))
    setSession(body)
  }
  function logout() {
    localStorage.removeItem('procurehub-session')
    setSession(null)
  }

  if (!session) return <Login onLogin={login} />

  const token = session.accessToken
  return (
    <div className="app">
      <aside><div><p className="brand">ProcureHub</p><p className="eyebrow">{session.user.name}</p></div>
        <nav>{[['catalogue', 'Catalogue'], ['requisitions', 'Requisitions'], ['approvals', 'Approvals'], ['orders', 'Orders'], ['ai', 'AI assistants']].map(([key, label]) => <button key={key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)}>{label}</button>)}</nav>
        <button className="logout" onClick={logout}>Sign out</button>
      </aside>
      <main>{tab === 'catalogue' && <Catalogue token={token} />}{tab === 'requisitions' && <Requisitions token={token} user={session.user} />}{tab === 'approvals' && <Approvals token={token} />}{tab === 'orders' && <Orders token={token} />}{tab === 'ai' && <AiAssistant token={token} />}</main>
    </div>
  )
}
