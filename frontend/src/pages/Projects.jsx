import { Bot, ChevronRight, Globe, Pencil, Presentation, Trash2, Zap } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, haptic, openLink } from '../api'
import { Cell, Group, Icon, Screen, ready } from '../components/ui'
import { Skeleton, confirmSheet, toast } from '../components/feedback'
import Mascot from '../components/Mascot'
import TemplateCatalog, { Miniature } from '../components/TemplateCatalog'
import TemplateForm from '../components/TemplateForm'

const KIND = { site: [Globe, 'blue', 'Sayt'], presentation: [Presentation, 'yellow', 'Taqdimot'], bot: [Bot, 'green', 'Bot'] }

function BotForm({ onDone, onCancel }) {
  const [token, setToken] = useState('')
  const [description, setDescription] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    try { onDone(await api('/api/projects/bot', { method: 'POST', body: { token: token.trim(), description } })) }
    catch (err) { toast(err.message, 'error') }
    setBusy(false)
  }

  return (
    <form className="card-form" onSubmit={submit}>
      <h3>Telegram bot yasash</h3>
      <ol className="muted small steps">
        <li>@BotFather ga yozing va <code>/newbot</code> bilan bot oching.</li>
        <li>U bergan tokenni pastga qo'ying. Token shifrlangan holda saqlanadi.</li>
        <li>Bot nima qilishini batafsil yozing: kimga xizmat qiladi, narxlar, ish vaqti, kontaktlar.</li>
      </ol>
      <input placeholder="123456789:AA..." value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" />
      <textarea rows={5} placeholder="Masalan: Bu bot mening gul do'konim yordamchisi. Guldastalar 150 000 so'mdan…"
                value={description} onChange={(e) => setDescription(e.target.value)} />
      <div className="row gap">
        <button type="button" className="btn" onClick={onCancel}>Bekor</button>
        <button className="btn primary grow" disabled={busy || token.length < 20 || description.length < 20}>
          {busy ? 'Ulanmoqda…' : 'Botni yaratish'}
        </button>
      </div>
      <p className="muted small">Bot har bir javob uchun 1 kredit sarflaydi va tarif faol bo'lganda ishlaydi.</p>
    </form>
  )
}

export default function Projects({ me, onBack, refresh, openChat }) {
  const [items, setItems] = useState(null)
  const [botForm, setBotForm] = useState(false)
  const [specs, setSpecs] = useState(null)
  const [tpl, setTpl] = useState(null) // { kind, spec, project? }
  const [catalog, setCatalog] = useState(false)

  const load = () => api('/api/projects').then(setItems).catch(() => setItems([]))
  useEffect(() => {
    load()
    api('/api/projects/templates').then(setSpecs).catch(() => {})
  }, [])

  const findSpec = (p) => {
    if (!specs) return null
    const list = p.kind === 'bot' ? specs.bots : specs.sites
    return list.find((s) => s.key === p.template)
  }
  const edit = (p) => {
    if (p.template) {
      const spec = findSpec(p)
      if (spec) { setTpl({ kind: p.kind === 'bot' ? 'bot' : 'site', spec, project: p }); window.scrollTo(0, 0) }
      return
    }
    openChat(`#${p.id} raqamli «${p.title}» loyihasiga o'zgartirish: `)
  }

  const remove = async (p) => {
    if (!(await confirmSheet({ title: `«${p.title}» o'chirilsinmi?`, text: "Sayt yoki bot darhol to'xtaydi.", ok: "O'chirish", danger: true }))) return
    await api(`/api/projects/${p.id}`, { method: 'DELETE' }).then(() => toast("O'chirildi", 'success')).catch((e) => toast(e.message, 'error'))
    load()
  }

  const back = () => {
    if (tpl) setTpl(null)
    else if (catalog) setCatalog(false)
    else if (botForm) setBotForm(false)
    else onBack()
    window.scrollTo(0, 0)
  }
  const done = () => { setTpl(null); setCatalog(false); haptic('heavy'); load(); refresh(); window.scrollTo(0, 0) }
  const preview = specs?.sites.slice(0, 3) || []

  return (
    <Screen title={tpl ? (tpl.project ? 'Tahrirlash' : 'Shablon') : catalog ? 'Sayt katalogi' : 'Loyihalarim'} onBack={back}>
      {tpl && specs ? (
        <TemplateForm key={tpl.project?.id || tpl.spec.key} kind={tpl.kind} spec={tpl.spec}
                      project={tpl.project} onCancel={back} onDone={done} />
      ) : catalog && specs ? (
        <TemplateCatalog specs={specs} onPick={(spec) => { setTpl({ kind: 'site', spec }); window.scrollTo(0, 0) }} />
      ) : botForm ? (
        <BotForm onCancel={() => setBotForm(false)}
                 onDone={() => { setBotForm(false); haptic('heavy'); load(); refresh() }} />
      ) : (
        <>
        <p className="muted small">Riko yasagan saytlar, taqdimotlar va botlar. Tarif faol ekan, ular 24/7 ishlaydi.</p>
        <div className="new-grid">
          {[
            [Globe, 'blue', 'AI sayt', 'ai_sites', () => openChat('Menga bir sahifali sayt yasab ber: ')],
            [Presentation, 'yellow', 'Taqdimot', 'ai_sites', () => openChat('Shu mavzuda taqdimot tayyorla: ')],
            [Bot, 'green', 'AI bot', 'ai_bots', () => setBotForm(true)],
          ].map(([icon, tone, label, feat, go]) => (
            <button key={label} className={`new-card${ready(me, feat) ? '' : ' dim'}`}
                    onClick={() => (ready(me, feat) ? go() : toast(`${label} tez kunda ishga tushadi 🛠`))}>
              <Icon as={icon} tone={tone} />{label}
              {!ready(me, feat) && <span className="soon">Tez kunda</span>}
            </button>
          ))}
        </div>
        </>
      )}
      {!tpl && !catalog && !botForm && specs && (
        <>
          <div className="section-head"><h3>Tayyor shablonlar</h3><span className="tpl-badge"><Zap size={13} /> AI'siz, darhol</span></div>
          <button className="catalog-banner" onClick={() => { setCatalog(true); window.scrollTo(0, 0) }}>
            <span className="cb-minis">
              {preview.map((s) => <span key={s.key} className="cb-mini"><Miniature src={`/t/${s.key}`} height={700} /></span>)}
            </span>
            <span className="cb-text">
              <b>{specs.sites.length} xil sayt</b>
              <span>Do'kon, restoran, salon, klinika, o'quv markaz, to'y taklifnomasi va boshqalar</span>
            </span>
            <ChevronRight size={22} />
          </button>
          {specs.bots.map((s) => (
            <button key={s.key} className="tpl-card" onClick={() => { setTpl({ kind: 'bot', spec: s }); window.scrollTo(0, 0) }}>
              <Icon as={Bot} tone="green" />
              <span className="tpl-text"><b>{s.title}</b><span className="muted small">{s.desc}</span></span>
              <ChevronRight size={20} className="muted" />
            </button>
          ))}
        </>
      )}
      {(tpl || catalog || botForm) ? null : items === null ? <Skeleton rows={3} /> : items.length === 0 ? (
        <div className="empty"><Mascot mood="notes" size={110} />Hali loyiha yo'q. Yuqoridan birini tanlang.</div>
      ) : (
        <Group>
          {items.map((p) => {
            const [icon, tone, label] = KIND[p.kind]
            return (
              <Cell key={p.id} icon={<Icon as={icon} tone={tone} />} title={p.title}
                    subtitle={`${label}${p.template ? ' · shablon' : ''} · ${p.kind === 'bot' ? `@${p.bot_username}` : p.url.replace(/^https?:\/\//, '')}`}
                    onClick={() => openLink(p.url)}
                    right={(
                      <span className="row">
                        {(p.kind !== 'bot' || p.template) && <button className="icon-btn" onClick={(e) => { e.stopPropagation(); edit(p) }} aria-label="Tahrirlash"><Pencil size={18} /></button>}
                        <button className="icon-btn" onClick={(e) => { e.stopPropagation(); remove(p) }} aria-label="O'chirish"><Trash2 size={18} /></button>
                      </span>
                    )} />
            )
          })}
        </Group>
      )}
    </Screen>
  )
}
