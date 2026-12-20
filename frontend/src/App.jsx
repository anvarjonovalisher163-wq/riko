import { useCallback, useEffect, useState } from 'react'
import { api, haptic, tg } from './api'
import { TabIcon, ready } from './components/ui'
import { ConfirmHost, Toaster, toast } from './components/feedback'
import { currentTheme, onThemeChange } from './theme'
import ModelSheet from './components/ModelSheet'
import Mascot, { mascotSrc } from './components/Mascot'
import Agent from './pages/Agent'
import Explore from './pages/Explore'
import Imagine from './pages/Imagine'
import Settings from './pages/Settings'
import Chat from './pages/Chat'
import CreateMedia from './pages/CreateMedia'
import Paywall from './pages/Paywall'
import Projects from './pages/Projects'
import Reminders from './pages/Reminders'
import Earn from './pages/Earn'
import Dialogs from './pages/Dialogs'

const TABS = [
  { key: 'agent', label: 'Asosiy' },
  { key: 'explore', label: 'Kashf' },
  { key: 'imagine', label: 'Studiya' },
  { key: 'settings', label: 'Profil' },
]

export default function App() {
  const [me, setMe] = useState(null)
  const [error, setError] = useState('')
  const [tab, setTab] = useState('agent')
  const [stack, setStack] = useState([])          // overlay screens: [{ name, ...props }]
  const [modelSheet, setModelSheet] = useState(false)
  const [theme, setTheme] = useState(currentTheme())
  useEffect(() => onThemeChange(setTheme), [])

  const refresh = useCallback(async () => {
    try { setMe(await api('/api/me')) } catch (e) { setError(e.message) }
  }, [])
  useEffect(() => { refresh() }, [refresh])

  const push = (name, props = {}) => {
    const kind = props.kind || 'image'
    if (name === 'create' && !ready(me, kind)) {
      haptic('light')
      toast(`${kind === 'video' ? 'Video' : 'Rasm'} yaratish tez kunda ishga tushadi 🛠`)
      return
    }
    setStack((s) => [...s, { name, ...props }])
  }
  const pop = () => { setStack((s) => s.slice(0, -1)); refresh() }
  const top = stack[stack.length - 1]

  // Telegram back button pops overlay screens
  useEffect(() => {
    const back = tg?.BackButton
    if (!back) return
    if (top) { back.show(); back.onClick(pop) } else back.hide()
    return () => back.offClick(pop)
  })

  // header colour follows the screen (blue hero on the Agent tab)
  useEffect(() => {
    try {
      const bg = theme === 'dark' ? '#0e0f11' : '#eceef1'
      const color = top?.name === 'paywall' ? '#17181c' : bg
      tg?.setHeaderColor?.(color)
      tg?.setBackgroundColor?.(bg)
      tg?.setBottomBarColor?.(bg)
    } catch { /* older clients */ }
  }, [tab, top, theme])

  if (error) {
    return (
      <div className="center-screen">
        <Mascot mood="facepalm" size={130} className="center-mascot" />
        <h2>Nimadir xato ketdi</h2>
        <p className="muted">{error}</p>
        <p className="muted small">Ilovani Telegram ichida, bot menyusidan oching.</p>
      </div>
    )
  }
  if (!me) return <div className="center-screen"><Mascot mood="coding" size={120} className="float center-mascot" /></div>

  const nav = {
    me, setMe, refresh, push, pop,
    openChat: (draft = '', dialogId = null) => push('chat', { draft, dialogId }),
    openPro: () => push('paywall'),
    openModels: () => setModelSheet(true),
  }

  let overlay = null
  if (top) {
    const props = { ...nav, ...top, onBack: pop }
    overlay = {
      chat: <Chat {...props} />,
      create: <CreateMedia {...props} />,
      paywall: <Paywall {...props} />,
      projects: <Projects {...props} />,
      reminders: <Reminders {...props} />,
      earn: <Earn {...props} />,
      dialogs: <Dialogs {...props} />,
    }[top.name]
  }

  return (
    <>
      <div className="app" style={{ display: overlay ? 'none' : undefined }}>
        <div key={tab} className="tab-page">
          {tab === 'agent' && <Agent {...nav} />}
          {tab === 'explore' && <Explore {...nav} />}
          {tab === 'imagine' && <Imagine {...nav} />}
          {tab === 'settings' && <Settings {...nav} />}
        </div>
        <nav className="dock" aria-label="Bo'limlar">
          <div className="dock-pills glass">
            {TABS.map((t) => (
              <button key={t.key} className={tab === t.key ? 'active' : ''} aria-current={tab === t.key ? 'page' : undefined}
                      aria-label={t.label}
                      onClick={() => { if (tab !== t.key) haptic('light'); setTab(t.key); window.scrollTo(0, 0) }}>
                <TabIcon name={t.key} active={tab === t.key} />
                {tab === t.key && <span>{t.label}</span>}
              </button>
            ))}
          </div>
          <button className="dock-orb" onClick={() => { haptic('medium'); nav.openChat('') }} aria-label="Riko bilan suhbat">
            <img src={mascotSrc('hello')} alt="" />
          </button>
        </nav>
      </div>
      {overlay}
      {modelSheet && <ModelSheet {...nav} onClose={() => setModelSheet(false)} />}
      <ConfirmHost />
      <Toaster />
    </>
  )
}
