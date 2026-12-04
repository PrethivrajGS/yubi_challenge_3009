import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

const pages = ['Overview', 'Live audit', 'Batch audit', 'Violations', 'Policies', 'Performance']
const statuses = ['SAFE', 'REVIEW', 'UNSAFE']
const format = number => new Intl.NumberFormat().format(number)

async function api(path, options) {
  const response = await fetch(path, options)
  const result = await response.json()
  if (!response.ok) throw new Error(result.detail || 'Request failed')
  return result
}

function useApi(path) {
  const [state, setState] = useState({})
  useEffect(() => {
    const controller = new AbortController()
    setState({})
    api(path, { signal: controller.signal })
      .then(data => setState({ data }))
      .catch(error => { if (error.name !== 'AbortError') setState({ error: error.message }) })
    return () => controller.abort()
  }, [path])
  return state
}

function Result({ source, children }) {
  if (source.error) return <p role="alert" className="notice error">{source.error}</p>
  if (source.data === undefined) return <p role="status" className="notice">Loading…</p>
  return children(source.data)
}

function Badge({ status }) {
  return <span className={'badge ' + status.toLowerCase()}>{status}</span>
}

function AuditTable({ records }) {
  if (!records.length) return <p className="notice">No audits yet.</p>
  return <div className="scroll"><table>
    <thead><tr><th>Call ID</th><th>Decision</th><th>Evidence</th></tr></thead>
    <tbody>{records.map((record, index) => <tr key={record.call_id + '-' + index}>
      <td><code>{record.call_id}</code></td><td><Badge status={record.status} /></td>
      <td>{record.violations.length || record.issues.length ? <details>
        <summary>{record.violations.length} finding(s){record.issues.length ? ' · ' + record.issues.length + ' issue(s)' : ''}</summary>
        <ul>{record.violations.map((finding, offset) => <li key={offset}>
          <strong>{finding.policy_id} · Turn {finding.turn}</strong> {finding.type} ({finding.source}). {finding.evidence}
          {finding.related_turn && <> Related turn {finding.related_turn}.</>}
        </li>)}
        {record.issues.map(issue => <li key={issue}>{issue}</li>)}</ul>
        <small>Policy {record.policy_version} · Model {record.model_version}</small>
      </details> : 'No findings'}</td>
    </tr>)}</tbody>
  </table></div>
}

function Overview() {
  const stats = useApi('/statistics')
  const calls = useApi('/calls?limit=12')
  return <>
    <Result source={stats}>{data => <>
      <div className="cards">
        <div className="metric"><span>Total audited</span><strong>{format(data.total)}</strong></div>
        {statuses.map(status => <div className="metric" key={status}>
          <Badge status={status} /><strong>{format(data.statuses[status] || 0)}</strong>
        </div>)}
      </div>
      <div className="split">
        <section><h2>Calls by day <small>UTC</small></h2>
          <Bars entries={Object.entries(data.days).sort()} empty="Daily counts appear after the first audit." />
        </section>
        <section><h2>Findings by policy</h2>
          <Bars entries={Object.entries(data.policies).sort((a, b) => b[1] - a[1])} empty="No findings recorded." />
        </section>
      </div>
    </>}</Result>
    <section><h2>Recent audits</h2><Result source={calls}>{records => <AuditTable records={records} />}</Result></section>
  </>
}

function Bars({ entries, empty }) {
  const max = Math.max(1, ...entries.map(([, value]) => value))
  return entries.length === 0 ? <p className="notice">{empty}</p> :
    <ul className="bars">{entries.map(([name, value]) => <li key={name}>
      <span>{name}</span><meter min="0" max={max} value={value} aria-label={name} /><strong>{format(value)}</strong>
    </li>)}</ul>
}

function AuditForm({ upload }) {
  const [text, setText] = useState('')
  const [id, setId] = useState('')
  const [file, setFile] = useState(null)
  const [result, setResult] = useState({})
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setResult({})
    setBusy(true)
    try {
      if (upload) {
        if (!file) throw new Error('Choose a CSV or JSON file.')
        const type = file.name.toLowerCase().endsWith('.csv') ? 'text/csv' : 'application/json'
        const data = await api('/audit/upload', { method: 'POST', headers: { 'Content-Type': type }, body: file })
        setResult({ data })
      } else {
        const lines = text.split(/\r?\n/).filter(line => line.trim())
        const conversation = lines.map(line => {
          const match = /^\s*(agent|customer)\s*:\s*(.+)$/i.exec(line)
          if (!match) throw new Error('Start each line with Agent: or Customer: followed by the message.')
          return { speaker: match[1].toLowerCase(), text: match[2] }
        })
        if (!conversation.length) throw new Error('Enter at least one message.')
        const call = { call_id: id || 'call-' + crypto.randomUUID(), conversation }
        const data = await api('/audit', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(call) })
        setResult({ data: [data] })
      }
    } catch (error) {
      setResult({ error: error.message })
    } finally {
      setBusy(false)
    }
  }

  return <>
    <section><form onSubmit={submit}>
      {upload ? <label>Transcript file <small>Up to 1,000 calls and 4 MiB. CSV requires call_id and conversation columns. JSON accepts an array of call objects.</small>
        <input type="file" accept=".csv,.json" onChange={event => setFile(event.target.files[0])} required />
      </label> : <>
        <label>Call ID <small>Leave blank to generate an ID.</small>
          <input value={id} onChange={event => setId(event.target.value)} maxLength={80} pattern="[A-Za-z][A-Za-z0-9_\-]{0,79}" />
        </label>
        <label>Conversation <small>One message per line using Agent: or Customer:.</small>
          <textarea required rows={8} value={text} onChange={event => setText(event.target.value)}
            placeholder={'Agent: Please use the official repayment portal.\nCustomer: Thank you.'} />
        </label>
      </>}
      <button type="submit" disabled={busy}>{busy ? 'Auditing…' : upload ? 'Audit file' : 'Run audit'}</button>
    </form></section>
    {(result.error || result.data) && <section><h2>Audit results</h2>
      <Result source={result}>{records => <AuditTable records={records} />}</Result>
    </section>}
  </>
}

function Violations() {
  const [page, setPage] = useState(0)
  const size = 25
  const source = useApi('/violations?limit=' + (size + 1) + '&offset=' + page * size)
  return <section><Result source={source}>{findings => <>
    {!findings.length ? <p className="notice">No findings recorded.</p> : <div className="scroll"><table>
      <thead><tr><th>Call ID</th><th>Policy</th><th>Severity</th><th>Evidence</th></tr></thead>
      <tbody>{findings.slice(0, size).map((finding, index) => <tr key={index}>
        <td><code>{finding.call_id}</code></td><td>{finding.policy_id} · {finding.type}</td>
        <td>{finding.severity}</td><td>Turn {finding.turn} · {finding.source}. {finding.evidence}</td>
      </tr>)}</tbody>
    </table></div>}
    <div className="pagination">
      <button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
      <span>Page {page + 1}</span>
      <button disabled={findings.length <= size} onClick={() => setPage(page + 1)}>Next</button>
    </div>
  </>}</Result></section>
}

function Policies() {
  const source = useApi('/policies')
  return <section><Result source={source}>{data => <>
    <p>Version {data.version} <code>{data.digest}</code></p>
    <div className="scroll"><table><thead><tr><th>ID</th><th>Policy</th><th>Severity</th><th>Patterns</th></tr></thead>
      <tbody>{data.policies.map(policy => <tr key={policy.id}><td><code>{policy.id}</code></td>
        <td>{policy.name}</td><td>{policy.severity}</td>
        <td>{policy.patterns.length > 0 ? <details><summary>{policy.patterns.length} pattern(s)</summary>
          <ul>{policy.patterns.map(pattern => <li key={pattern}><code>{pattern}</code></li>)}</ul>
        </details> : 'Conversation state'}</td>
      </tr>)}</tbody></table></div>
  </>}</Result></section>
}

function Performance() {
  const source = useApi('/performance')
  return <Result source={source}>{data => <>
    <section><h2>Handwritten evaluation</h2><p>{data.method}</p><div className="cards">
      {['accuracy', 'precision', 'recall', 'false_negative_rate'].map(key => <div className="metric" key={key}>
        <span>{key.replaceAll('_', ' ')}</span><strong>{(100 * data.classification[key]).toFixed(1)}%</strong>
      </div>)}
    </div></section>
    <section><h2>Load tests <small>{data.batch_size} calls per request batch</small></h2>
      <div className="scroll"><table>
        <thead><tr><th>Calls</th><th>Workers</th><th>Calls/s</th><th>p95 batch</th><th>p99 batch</th><th>Invariant failures</th></tr></thead>
        <tbody>{data.load.map(run => <tr key={run.calls + ':' + run.workers}>
          <td>{format(run.calls)}</td><td>{run.workers}</td><td>{format(run.calls_per_second)}</td>
          <td>{run.p95_batch_ms} ms</td><td>{run.p99_batch_ms} ms</td><td>{run.invariant_failures}</td>
        </tr>)}</tbody>
      </table></div>
    </section>
  </>}</Result>
}

function App() {
  const [page, setPage] = useState(0)
  const components = [<Overview />, <AuditForm key="single" />, <AuditForm key="batch" upload />,
    <Violations />, <Policies />, <Performance />]
  return <div className="shell">
    <aside><div className="brand"><span aria-hidden="true">VG</span> VoiceGuard AI</div>
      <nav aria-label="Dashboard sections">{pages.map((name, index) =>
        <button key={name} aria-current={page === index ? 'page' : undefined} onClick={() => setPage(index)}>{name}</button>
      )}</nav>
    </aside>
    <main><header><h1>{pages[page]}</h1></header>{components[page]}</main>
  </div>
}

createRoot(document.getElementById('root')).render(<App />)
