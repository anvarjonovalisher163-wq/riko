import { useEffect, useState } from 'react'
import { AlarmClock, ArrowUp, Check, ChevronDown, Globe, Image as ImageIcon, Languages, MessageCircle, Plus, Send, Zap } from 'lucide-react'
import { api, haptic } from '../api'
import Mascot, { timeMood } from '../components/Mascot'
import { Cell, Group, Icon, ready } from '../components/ui'
import { toast } from '../components/feedback'
import { SKILLS, skillBody } from '../skills'

const QUICK = [
  { icon: AlarmClock, label: 'Eslatma', draft: 'Ertaga 9:00 da ' },
  { icon: ImageIcon, label: 'Rasm', create: 'image' },
  { icon: Globe, label: 'Sayt', draft: 'Menga bir sahifali sayt yasab ber: ' },
  { icon: Languages, label: 'Tarjima', draft: 'Tarjima qil: ' },
]

function greeting() {
  const h = new Date().getHours()
  return h < 5 ? 'Xayrli tun' : h < 12 ? 'Xayrli tong' : h < 18 ? 'Xayrli kun' : 'Xayrli kech'
}

export default function Agent({ me, openChat, openPro, openModels, push }) {
  const [reminders, setReminders] = useState(null)
  const [dialogs, setDialogs] = useState([])
  const [adding, setAdding] = useState('')
  const model = me.models.find((m) => m.key === me.model_key)

  useEffect(() => {
    api('/api/reminders').then(setReminders).catch(() => setReminders([]))
    api('/api/dialogs').then(setDialogs).catch(() => {})
  }, [])

  const added = (s) => reminders?.some((r) => r.text === s.text)
  const addSkill = async (s) => {
    if (added(s)) { push('reminders'); return }
    setAdding(s.key)
    try {
      await api('/api/reminders', { method: 'POST', body: skillBody(s) })
      setReminders(await api('/api/reminders'))
      haptic('medium')
      toast(`«${s.title}» yoqildi`, 'success')
    } catch (e) { toast(e.message, 'error') }
    setAdding('')
  }

  return (
    <div className="page">
      <header className="home-head">
        <div className="avatar">{(me.first_name || 'R')[0]}</div>
        <div className="hello">
          <span>{greeting()},</span>
          <b className="ellipsis">{me.first_name || "do'stim"}</b>
        </div>
        {me.plan !== 'pro' && <button className="pill-btn" onClick={openPro}><Zap size={14} fill="currentColor" /> Pro</button>}
        <button className="round-btn" onClick={() => push('reminders')} aria-label="Eslatmalar"><AlarmClock size={20} /></button>
      </header>

      <section className="hero-card">
        <button className="model-pill" onClick={openModels}>{model?.label} <ChevronDown size={14} /></button>
        <Mascot mood={timeMood()} size={150} className="float" />
        <h1>Bugun nima<br />qilamiz?</h1>
        <div className="chips">
          {QUICK.map((q) => (
            <button key={q.label} className={`chip${q.create && !ready(me, q.create) ? ' dim' : ''}`}
                    onClick={() => (q.create ? push('create', { kind: q.create }) : openChat(q.draft))}>
              <q.icon size={15} />{q.label}
            </button>
          ))}
        </div>
        <button className="ask-pill" onClick={() => openChat('')}>
          <span>Riko'ga yozing…</span>
          <span className="send" aria-hidden="true"><ArrowUp size={20} strokeWidth={2.4} /></span>
        </button>
      </section>

      <Group bare title="Ko'nikmalar" action={<button className="link" onClick={() => push('reminders')}>Hammasi</button>}>
        <div className="skill-grid">
          {SKILLS.slice(0, 4).map((s) => (
            <button key={s.key} className="skill-card" onClick={() => addSkill(s)}>
              <span className="skill-art"><Mascot mood={s.mood} size={104} /></span>
              <span className={`plus ${added(s) ? 'on' : ''}`} aria-label={added(s) ? 'Yoqilgan' : "Qo'shish"}>
                {adding === s.key ? <span className="spinner" style={{ width: 14, height: 14, margin: 0, borderWidth: 2 }} />
                  : added(s) ? <Check size={16} strokeWidth={3} /> : <Plus size={18} />}
              </span>
              <b>{s.title}</b>
              <span className="cell-sub">{s.saves}</span>
            </button>
          ))}
        </div>
      </Group>

      {dialogs.length > 0 && (
        <Group bare title="Suhbatlar" action={<button className="link" onClick={() => push('dialogs')}>Hammasi</button>}>
          <div className="cell-list">
            {dialogs.slice(0, 3).map((d) => (
              <Cell key={d.id} icon={<Icon as={d.source === 'telegram' ? Send : MessageCircle} tone="gray" />}
                    title={d.title} subtitle={d.source === 'telegram' ? 'Telegram chat' : 'Ilovada'}
                    onClick={() => openChat('', d.id)} />
            ))}
          </div>
        </Group>
      )}
    </div>
  )
}
