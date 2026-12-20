import { ArrowRight, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

const W = 390 // phone width the miniature is rendered at

/** A live, scaled-down page inside a card. Loads only once it scrolls near the screen. */
export function Miniature({ src, srcDoc, height = 640 }) {
  const box = useRef(null)
  const [scale, setScale] = useState(0.4)
  const [show, setShow] = useState(false)
  useEffect(() => {
    const el = box.current
    if (!el) return
    const ro = new ResizeObserver(() => setScale(el.clientWidth / W))
    ro.observe(el)
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setShow(true); io.disconnect() } }, { rootMargin: '300px' })
    io.observe(el)
    return () => { ro.disconnect(); io.disconnect() }
  }, [])
  return (
    <div className="mini" ref={box} style={{ height: height * scale }}>
      {show && (
        <iframe title="ko'rinish" src={src} srcDoc={srcDoc} sandbox="allow-scripts" tabIndex={-1} scrolling="no"
                style={{ width: W, height, transform: `scale(${scale})` }} />
      )}
    </div>
  )
}

/** Full-screen live page with an action bar. */
export function PagePreview({ src, srcDoc, title, action, onAction, onClose }) {
  return (
    <div className="page-preview">
      <div className="pp-bar">
        <button className="round-btn" onClick={onClose} aria-label="Yopish"><X size={20} /></button>
        <b>{title}</b>
        <span className="round-btn ghost" />
      </div>
      <iframe title={title} src={src} srcDoc={srcDoc} sandbox="allow-scripts allow-popups" />
      {action && (
        <div className="pp-action">
          <button className="btn primary" onClick={onAction}>{action} <ArrowRight size={18} /></button>
        </div>
      )}
    </div>
  )
}

export default function TemplateCatalog({ specs, onPick }) {
  const [cat, setCat] = useState('Hammasi')
  const [preview, setPreview] = useState(null)
  const cats = ['Hammasi', ...specs.categories.filter((c) => specs.sites.some((s) => s.category === c))]
  const list = specs.sites.filter((s) => cat === 'Hammasi' || s.category === cat)

  return (
    <>
      <div className="catalog-intro">
        <h3>{specs.sites.length} xil sayt shabloni</h3>
        <p className="muted small">Birini tanlang, ma'lumotlaringizni yozing: sayt darhol tayyor. AI kerak emas.</p>
      </div>
      <div className="chips scroll">
        {cats.map((c) => (
          <button key={c} className={`chip${c === cat ? ' on' : ''}`} onClick={() => setCat(c)}>{c}</button>
        ))}
      </div>
      <div className="catalog">
        {list.map((s) => (
          <button key={s.key} className="cat-card" onClick={() => setPreview(s)}>
            <Miniature src={`/t/${s.key}`} />
            <span className="cat-meta">
              <b>{s.art} {s.title}</b>
              <span className="muted small">{s.desc}</span>
            </span>
          </button>
        ))}
      </div>
      {preview && (
        <PagePreview src={`/t/${preview.key}`} title={preview.title} action="Shu shablonni tanlash"
                     onClose={() => setPreview(null)} onAction={() => { const s = preview; setPreview(null); onPick(s) }} />
      )}
    </>
  )
}
