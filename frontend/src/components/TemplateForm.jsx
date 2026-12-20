import { Check, Eye, ImagePlus, Loader2, Plus, Trash2, X } from 'lucide-react'
import { useRef, useState } from 'react'
import { api } from '../api'
import { toast } from './feedback'
import { PagePreview } from './TemplateCatalog'

const blankRow = (fields) => Object.fromEntries(fields.map((f) => [f.key, '']))

/** Shrink on the phone first (photos are often 5–10 MB), then upload. */
async function fileToDataUrl(file) {
  const bmp = await createImageBitmap(file)
  const k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height))
  const c = document.createElement('canvas')
  c.width = Math.round(bmp.width * k)
  c.height = Math.round(bmp.height * k)
  c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height)
  return file.type === 'image/png' && file.size < 1_500_000 ? c.toDataURL('image/png') : c.toDataURL('image/jpeg', 0.85)
}

function ImageField({ value, onChange, small }) {
  const input = useRef(null)
  const [busy, setBusy] = useState(false)
  const pick = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setBusy(true)
    try {
      const { url } = await api('/api/projects/upload', { method: 'POST', body: { data: await fileToDataUrl(file) } })
      onChange(url)
    } catch (err) { toast(err.message || "Rasm yuklanmadi", 'error') }
    setBusy(false)
  }
  return (
    <div className={`tf-image${small ? ' small' : ''}`}>
      <input ref={input} type="file" accept="image/*" hidden onChange={pick} />
      {value ? (
        <>
          <img src={value} alt="" onClick={() => input.current?.click()} />
          <button type="button" className="tf-img-x" aria-label="Olib tashlash" onClick={() => onChange('')}><X size={14} /></button>
        </>
      ) : (
        <button type="button" className="tf-img-add" onClick={() => input.current?.click()} disabled={busy}>
          {busy ? <Loader2 size={20} className="spin" /> : <ImagePlus size={20} />}
          {!small && <span>{busy ? 'Yuklanmoqda…' : 'Rasm tanlash'}</span>}
        </button>
      )}
    </div>
  )
}

function ListField({ field, value, onChange }) {
  const rows = value || []
  const set = (i, k, v) => onChange(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)))
  const imgField = field.fields.find((sf) => sf.type === 'image')
  const textFields = field.fields.filter((sf) => sf.type !== 'image')
  return (
    <div className="tf-list">
      {rows.map((row, i) => (
        <div className="tf-row" key={i}>
          {imgField && <ImageField small value={row[imgField.key]} onChange={(v) => set(i, imgField.key, v)} />}
          <div className="tf-row-fields">
            {textFields.map((sf) => (['desc', 'a'].includes(sf.key)
              ? <textarea key={sf.key} rows={2} placeholder={sf.label} maxLength={sf.max}
                          value={row[sf.key] || ''} onChange={(e) => set(i, sf.key, e.target.value)} />
              : <input key={sf.key} placeholder={sf.label} maxLength={sf.max} className={sf.key === 'emoji' ? 'tf-emoji' : ''}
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

function ThemeField({ field, value, onChange }) {
  // site templates: {name: [hero, accent, bg]}; older specs: list of names
  const opts = Array.isArray(field.options) ? Object.fromEntries(field.options.map((o) => [o, ['#222', '#5a6cf0', '#fff']])) : field.options
  return (
    <div className="tf-themes">
      {Object.entries(opts).map(([name, [hero, acc, bg]]) => (
        <button type="button" key={name} aria-label={name} className={`tf-swatch${value === name ? ' on' : ''}`}
                style={{ background: `conic-gradient(${hero} 0 50%, ${acc} 0 75%, ${bg} 0)` }} onClick={() => onChange(name)}>
          {value === name && <Check size={16} color="#fff" style={{ filter: 'drop-shadow(0 1px 2px #0008)' }} />}
        </button>
      ))}
    </div>
  )
}

/**
 * Form generated from a template spec. `project` set → edits it (free); otherwise creates.
 * New site forms start from the template's sample so people see what goes where.
 */
export default function TemplateForm({ kind, spec, project, onDone, onCancel }) {
  const [data, setData] = useState(() => project?.data || (kind === 'site' ? structuredClone(spec.sample) : {}))
  const [token, setToken] = useState('')
  const [busy, setBusy] = useState(false)
  const [preview, setPreview] = useState(null)
  const set = (k, v) => setData((d) => ({ ...d, [k]: v }))
  const editing = !!project

  const filled = (f) => (Array.isArray(data[f.key]) ? data[f.key].length : String(data[f.key] || '').trim())
  const missing = spec.fields.find((f) => f.required && !filled(f))
  const ready = !missing && (editing || kind !== 'bot' || token.trim().length >= 20)

  const clearSample = () => {
    const keep = { theme: data.theme }
    setData(keep)
    toast("Namuna tozalandi: o'z ma'lumotlaringizni yozing")
  }

  const showPreview = async () => {
    try {
      const { html } = await api(`/api/projects/templates/${spec.key}/preview`, { method: 'POST', body: { data } })
      setPreview(html)
    } catch (err) { toast(err.message, 'error') }
  }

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
        <h3>{spec.art ? `${spec.art} ` : ''}{spec.title}</h3>
        <span className="muted small">{spec.desc}</span>
        {kind === 'site' && !editing && (
          <button type="button" className="tf-clear" onClick={clearSample}><Trash2 size={14} /> Namunani tozalash</button>
        )}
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
          {f.type === 'textarea' || (f.type === 'text' && f.max >= 200) ? (
            <textarea rows={f.type === 'textarea' ? 3 : 2} maxLength={f.max} placeholder={f.placeholder || ''}
                      value={data[f.key] || ''} onChange={(e) => set(f.key, e.target.value)} />
          ) : f.type === 'list' ? (
            <ListField field={f} value={data[f.key]} onChange={(v) => set(f.key, v)} />
          ) : f.type === 'theme' ? (
            <ThemeField field={f} value={data.theme} onChange={(v) => set('theme', v)} />
          ) : f.type === 'image' ? (
            <ImageField value={data[f.key]} onChange={(v) => set(f.key, v)} />
          ) : f.type === 'datetime' ? (
            <input type="datetime-local" value={data[f.key] || ''} onChange={(e) => set(f.key, e.target.value)} />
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

      <div className="tf-actions">
        <button type="button" className="btn" onClick={onCancel}>Bekor</button>
        {kind === 'site' && (
          <button type="button" className="btn" onClick={showPreview} disabled={!!missing}><Eye size={16} /> Ko'rish</button>
        )}
        <button className="btn primary grow" disabled={busy || !ready}>
          {busy ? 'Kuting…' : editing ? 'Saqlash' : kind === 'bot' ? 'Botni ishga tushirish' : 'Yaratish'}
        </button>
      </div>
      <p className="muted small">
        {missing ? `«${missing.label}» ni to'ldiring.`
          : editing ? "O'zgartirish bepul, darhol yangilanadi."
            : kind === 'bot' ? "AI ishlatilmaydi: yaratish 5 kredit, javoblar bepul. Tarif faol bo'lganda ishlaydi."
              : 'AI ishlatilmaydi: 5 kredit, sayt darhol tayyor. Keyin istalgancha bepul tahrirlaysiz.'}
      </p>

      {preview && <PagePreview srcDoc={preview} title="Saytingiz shunday ko'rinadi" onClose={() => setPreview(null)} />}
    </form>
  )
}
