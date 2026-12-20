// Building blocks shared by the screens (iOS-style grouped lists, glass chrome).
import { ChevronLeft, ChevronRight, Compass, House, UserRound, WandSparkles } from 'lucide-react'

// Tinted icon tiles: the icon takes the tone colour on a soft wash of it.
export const TONES = {
  blue: '#2f6bff', green: '#16a34a', orange: '#f97316', violet: '#7c3aed', pink: '#ec4899',
  cyan: '#0891b2', yellow: '#d97706', red: '#e11d48', gray: '#64748b', indigo: '#4f46e5',
}

export function Icon({ as: Comp, tone = 'blue', size = 20 }) {
  const c = TONES[tone] || tone
  return (
    <span className="ico" style={{ color: `color-mix(in srgb, ${c} 70%, var(--text))`, background: `color-mix(in srgb, ${c} 9%, var(--card-2))` }}>
      <Comp size={size} strokeWidth={2.1} />
    </span>
  )
}

export function Group({ title, subtitle, action, bare = false, children }) {
  return (
    <section className="group">
      {(title || action) && (
        <div className="group-head">
          <div>
            {title && <h3>{title}</h3>}
            {subtitle && <p className="muted small">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {bare ? children : <div className="cell-list">{children}</div>}
    </section>
  )
}

export function Cell({ icon, title, subtitle, badge, value, onClick, right, chevron = true }) {
  return (
    <div className={`cell ${onClick ? 'tappable' : ''}`} role={onClick ? 'button' : undefined}
         tabIndex={onClick ? 0 : undefined} onClick={onClick}
         onKeyDown={(e) => { if (onClick && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); onClick() } }}>
      {icon}
      <span className="cell-body">
        <span className="cell-title">{title}{badge && <span className={`badge ${badge.toLowerCase()}`}>{badge}</span>}</span>
        {subtitle && <span className="cell-sub">{subtitle}</span>}
      </span>
      {value !== undefined && <span className="cell-value">{value}</span>}
      {right}
      {chevron && !right && onClick && <ChevronRight className="chev" size={20} />}
    </div>
  )
}

export function BackButton({ onClick, dark }) {
  return (
    <button className={`round-btn ${dark ? 'on-dark' : ''}`} onClick={onClick} aria-label="Orqaga">
      <ChevronLeft size={22} strokeWidth={2} />
    </button>
  )
}

/** Feature this server can't run yet (no key): shown as "Tez kunda". */
export const ready = (me, key) => !me?.features || me.features[key] !== false
export function Soon() { return <span className="soon">Tez kunda</span> }

export function Screen({ title, onBack, children, className = '' }) {
  return (
    <div className={`screen enter ${className}`}>
      <header className="screen-head glass">
        <BackButton onClick={onBack} />
        <b>{title}</b>
        <span className="round-btn ghost" />
      </header>
      <div className="screen-body">{children}</div>
    </div>
  )
}

export function Sheet({ onClose, title, children }) {
  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        {title && <h3 className="sheet-title">{title}</h3>}
        {children}
      </div>
    </div>
  )
}

export const TAB_ICONS = { agent: House, explore: Compass, imagine: WandSparkles, settings: UserRound }

export function TabIcon({ name, active }) {
  const I = TAB_ICONS[name]
  return <I size={21} strokeWidth={active ? 2.3 : 1.9} />
}
