import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { AlertCircle, ArrowDown, ArrowUp, ChevronDown, Coins, Globe, X, Image as ImageIcon, AlarmClock, Languages, Lightbulb, Loader2, ChevronRight } from 'lucide-react'
import { api, haptic, openLink, streamChat } from '../api'
import RichText from '../components/RichText'
import Mascot, { mascotSrc } from '../components/Mascot'
import { toast } from '../components/feedback'

const SUGGESTIONS = [
  { icon: AlarmClock, text: 'Ertaga 9:00 da yig\'ilishni eslat' },
  { icon: ImageIcon, text: 'Qor ostidagi Samarqand rasmini chiz' },
  { icon: Globe, text: 'Qahvaxonam uchun sayt yasab ber' },
  { icon: Languages, text: 'Inglizchaga tarjima qil: ' },
  { icon: Lightbulb, text: "Biznes g'oya ber, 1000$ bilan" },
]

function Attachment({ a }) {
  if (a.kind === 'image') return <img className="att-img" src={a.url} alt="" onClick={() => openLink(a.url)} />
  if (a.kind === 'video') return <video className="att-img" src={a.url} controls playsInline />
  return (
    <button className="att-site" onClick={() => openLink(a.url)}>
      <Globe size={20} />
      <span className="grow">{a.title || 'Sayt'}<span className="muted small block ellipsis">{a.url}</span></span>
      <ChevronRight size={18} className="chev" />
    </button>
  )
}

export default function Chat({ me, dialogId: initialId, draft, onBack, refresh, openModels }) {
  const [dialogId, setDialogId] = useState(initialId)
  const [title, setTitle] = useState('Yangi suhbat')
  const [messages, setMessages] = useState([])
  const [text, setText] = useState(draft || '')
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)       // { label, error }
  const [atBottom, setAtBottom] = useState(true)
  const list = useRef(null)
  const input = useRef(null)
  const sentDraft = useRef(false)

  useEffect(() => {
    if (!initialId) return
    api(`/api/dialogs/${initialId}/messages`).then((r) => {
      setTitle(r.dialog.title)
      setMessages(r.messages)
    }).catch((e) => toast(e.message, 'error'))
  }, [initialId])

  const scrollDown = (smooth = true) => list.current?.scrollTo({ top: list.current.scrollHeight, behavior: smooth ? 'smooth' : 'auto' })
  useEffect(() => { if (atBottom) scrollDown() }, [messages, status]) // eslint-disable-line react-hooks/exhaustive-deps

  // the input grows with its text, up to the CSS max-height
  useLayoutEffect(() => {
    const el = input.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight + 2}px`
  }, [text])

  const send = async (value) => {
    const body = (value ?? text).trim()
    if (!body || busy) return
    setBusy(true)
    setText('')
    setAtBottom(true)
    haptic()
    let id = dialogId
    try {
      if (!id) { id = (await api('/api/dialogs', { method: 'POST' })).id; setDialogId(id) }
    } catch (e) { toast(e.message, 'error'); setBusy(false); return }

    setMessages((m) => [...m, { id: `u${Date.now()}`, role: 'user', text: body, attachments: [] },
                              { id: 'live', role: 'assistant', text: '', attachments: [], live: true }])
    const patchLive = (fn) => setMessages((m) => m.map((x) => (x.id === 'live' ? fn(x) : x)))
    try {
      await streamChat(id, body, (ev) => {
        if (ev.type === 'text') { setStatus(null); patchLive((x) => ({ ...x, text: x.text + ev.delta })) }
        else if (ev.type === 'tool') setStatus(ev.status === 'start' ? { label: ev.label } : ev.status === 'error' ? { label: ev.label, error: true } : null)
        else if (ev.type === 'attachment') patchLive((x) => ({ ...x, attachments: [...x.attachments, ev] }))
        else if (ev.type === 'error') patchLive((x) => ({ ...x, text: x.text ? `${x.text}\n\n⚠ ${ev.message}` : `⚠ ${ev.message}` }))
      })
    } catch (e) {
      patchLive((x) => ({ ...x, text: `⚠ ${e.message}` }))
    }
    setMessages((m) => m.map((x) => (x.id === 'live' ? { ...x, id: `a${Date.now()}`, live: false } : x)))
    setStatus(null)
    setBusy(false)
    if (title === 'Yangi suhbat') setTitle(body.slice(0, 60))
    refresh()
  }

  // a draft coming from the home screen is sent right away; one ending in a space waits for the user
  useEffect(() => {
    if (draft && !initialId && !sentDraft.current && !draft.endsWith(' ')) {
      sentDraft.current = true
      send(draft)
    } else if (draft) input.current?.focus()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const pickSuggestion = (s) => {
    if (s.text.endsWith(' ')) { setText(s.text); input.current?.focus() } else send(s.text)
  }

  return (
    <div className="chat enter">
      <header className="chat-head">
        <span className="chat-avatar"><img src={mascotSrc(busy ? 'thinking' : 'hello')} alt="" /></span>
        <div className="chat-title">
          <button className="model-link" onClick={openModels}>
            {me.models.find((m) => m.key === me.model_key)?.label} <ChevronDown size={13} /> · <Coins size={12} className="coin" /> {me.credits}
          </button>
          <b className="ellipsis">{messages.length ? title : 'Riko'}</b>
        </div>
        <button className="round-btn" onClick={onBack} aria-label="Yopish"><X size={20} /></button>
      </header>
      <div className="messages" ref={list}
           onScroll={(e) => { const el = e.currentTarget; setAtBottom(el.scrollHeight - el.scrollTop - el.clientHeight < 80) }}>
        {messages.length === 0 && (
          <div className="chat-empty">
            <Mascot mood="idea" size={140} className="float" />
            <h2>Qanday yordam beray?</h2>
            <p className="muted center">Vazifangizni yozing yoki tanlang:</p>
            <div className="chips">
              {SUGGESTIONS.map((s) => (
                <button key={s.text} className="chip" onClick={() => pickSuggestion(s)}><s.icon size={15} />{s.text.trim()}</button>
              ))}
            </div>
          </div>
        )}
        {messages.length > 0 && <span className="day-stamp">Bugun · {new Date().toTimeString().slice(0, 5)}</span>}
        {messages.map((m) => (
          <div key={m.id} className={`msg ${m.role}`}>
            {m.role === 'assistant' && <span className="msg-avatar"><img src={mascotSrc('hello')} alt="" /></span>}
            <div className={`bubble ${m.role}`}>
              {m.text ? <RichText text={m.text} />
                : m.live && status ? (
                  <span className="status-pill">
                    {status.error ? <AlertCircle size={14} /> : <Loader2 size={14} style={{ animation: 'spin 1s linear infinite' }} />}
                    {status.label}{status.error ? '' : '…'}
                  </span>
                ) : m.live ? <span className="typing" aria-label="Yozmoqda"><i /><i /><i /></span> : null}
              {m.attachments?.map((a, i) => <Attachment key={i} a={a} />)}
            </div>
          </div>
        ))}
        {!atBottom && (
          <button className="to-bottom" onClick={() => { setAtBottom(true); scrollDown() }} aria-label="Pastga">
            <ArrowDown size={18} />
          </button>
        )}
      </div>
      <form className="composer" onSubmit={(e) => { e.preventDefault(); send() }}>
        <textarea ref={input} rows={1} placeholder="Xabar…" value={text} onChange={(e) => setText(e.target.value)}
                  aria-label="Xabar"
                  onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !('ontouchstart' in window)) { e.preventDefault(); send() } }} />
        <button className="send" disabled={busy || !text.trim()} aria-label="Yuborish">
          <ArrowUp size={20} strokeWidth={2.4} />
        </button>
      </form>
    </div>
  )
}
