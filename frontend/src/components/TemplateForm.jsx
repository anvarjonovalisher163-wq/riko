import { Check, Plus, X } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api'
import { toast } from './feedback'

const blankRow = (fields) => Object.fromEntries(fields.map((f) => [f.key, '']))

function ListField({ field, value, onChange }) {
  const rows = value || []
  const set = (i, k, v) => onChange(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)))
  return (
    <div className="tf-list">
      {rows.map((row, i) => (
        <div className="tf-row" key={i}>
          <div className="tf-row-fields">
            {field.fields.map((sf) => (sf.key === 'desc' || sf.key === 'a'
              ? <textarea key={sf.key} rows={2} placeholder={sf.label} maxLength={sf.max}
                          value={row[sf.key] || ''} onChange={(e) => set(i, sf.key, e.target.value)} />
              : <input key={sf.key} placeholder={sf.label} maxLength={sf.max}
                       value={row[sf.key] || ''} onChange={(e) => set(i, sf.key, e.target.value)} />))}
          </div>
          <button type="button" className="icon-btn" aria-label="Olib tashlash"
                  onClick={() => onChange(rows.filter((_, j) => j !== i))}><X size={18} /></button>
        </div>
      ))}
      {rows.length < field.max && (
        <button type="button" className="btn tf-add" onClick={() => onChange([...rows, blankRow(field.fields)])}>
          <Plus size={16} /> Qo'shish
        </button>
      )}
    </div>
  )
}

/**
 * Form generated from a template spec. `project` set → edits it (free); otherwise creates.
 * kind: 'site' | 'bot'
 */
export default function TemplateForm({ kind, spec, themes, project, onDone, onCancel }) {
  const [data, setData] = useState(() => project?.data || { theme: 'ink' })
  const [token, setToken] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k, v) => setData((d) => ({ ...d, [k]: v }))
  const editing = !!project

  const missing = spec.fields.find((f) => f.required && !(Array.isArray(data[f.key]) ? data[f.key].length : String(data[f.key] || '').trim()))
  const ready = !missing && (editing || kind !== 'bot' || token.trim().length >= 20)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    try {
      const res = editing
        ? await api(`/api/projects/${project.id}/data`, { method: 'PUT', body: { data } })
        : kind === 'bot'
          ? await api('/api/projects/bot-template', { method: 'POST', body: { token: token.trim(), template: spec.key, data } })
          : await api('/api/projects/site-template', { method: 'POST', body: { template: spec.key, data } })
      toast(editing ? 'Saqlandi' : kind === 'bot' ? 'Bot ishga tushdi!' : 'Sayt tayyor!', 'success')
      onDone(res)
    } catch (err) { toast(err.message, 'error') }
    setBusy(false)
  }

  return (
    <form className="card-form" onSubmit={submit}>
      <div className="tf-head">
        <h3>{spec.title}</h3>
        <span className="muted small">{spec.desc}</span>
      </div>

      {kind === 'bot' && !editing && (
        <div className="tf-field">
          <label>Bot tokeni</label>
          <ol className="muted small steps">
            <li>@BotFather da <code>/newbot</code> bilan bot oching.</li>
            <li>Bergan tokenni shu yerga qo'ying: u shifrlab saqlanadi.</li>
          </ol>
          <input placeholder="123456789:AA..." value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" />
        </div>
      )}

      {spec.fields.map((f) => (
        <div className="tf-field" key={f.key}>
          <label>{f.label}{f.required && <span className="tf-req"> *</span>}</label>
          {f.type === 'textarea' ? (
            <textarea rows={3} maxLength={f.max} placeholder={f.placeholder || ''}
                      value={data[f.key] || ''} onChange={(e) => set(f.key, e.target.value)} />
          ) : f.type === 'list' ? (
            <ListField field={f} value={data[f.key]} onChange={(v) => set(f.key, v)} />
          ) : f.type === 'theme' ? (
            <div className="tf-themes">
              {f.options.map((t) => (
                <button type="button" key={t} aria-label={t} className={`tf-swatch${data.theme === t ? ' on' : ''}`}
                        style={{ background: `linear-gradient(135deg, ${themes[t][0]} 50%, ${themes[t][2]} 50%)` }}
                        onClick={() => set('theme', t)}>
                  {data.theme === t && <Check size={16} color="#fff" />}
                </button>
              ))}
            </div>
          ) : f.type === 'toggle' ? (
            <label className="tf-toggle">
              <input type="checkbox" checked={!!data[f.key]} onChange={(e) => set(f.key, e.target.checked)} />
              <span className="muted small">{f.hint}</span>
            </label>
          ) : (
            <input maxLength={f.max} placeholder={f.placeholder || ''}
                   value={data[f.key] || ''} onChange={(e) => set(f.key, e.target.value)} />
          )}
        </div>
      ))}

      <div className="row gap">
        <button type="button" className="btn" onClick={onCancel}>Bekor</button>
        <button className="btn primary grow" disabled={busy || !ready}>
          {busy ? 'Kuting…' : editing ? 'Saqlash' : kind === 'bot' ? 'Botni ishga tushirish' : 'Saytni yaratish'}
        </button>
      </div>
      <p className="muted small">
        {editing ? "O'zgartirish bepul, darhol yangilanadi."
          : kind === 'bot' ? "AI ishlatilmaydi: yaratish 5 kredit, javoblar bepul. Tarif faol bo'lganda ishlaydi."
            : 'AI ishlatilmaydi: 5 kredit, sayt darhol tayyor. Keyin istalgancha bepul tahrirlaysiz.'}
      </p>
    </form>
  )
}
