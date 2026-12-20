import { useState } from 'react'
import { AlarmClock, Banknote, Bitcoin, Bot, Cake, Check, Clapperboard, GraduationCap, Languages, Lightbulb, Mail, Monitor,
  Newspaper, Palette, PenLine, Plus, Presentation, Search, Telescope, UtensilsCrossed } from 'lucide-react'
import { api, haptic } from '../api'
import { Cell, Group, Icon, Soon, ready } from '../components/ui'
import { toast } from '../components/feedback'
import { SKILLS, skillBody } from '../skills'

// Each item opens the chat with a starting prompt (ending with a space = user finishes it).
const SECTIONS = [
  {
    title: 'Asosiy',
    items: [
      { icon: Search, tone: 'blue', title: "Istalgan narsani so'rang", sub: 'Internetdan ham qidiraman', draft: '' },
      { icon: AlarmClock, tone: 'orange', title: 'Eslatma qo\'yish', sub: 'Kerakli paytda yozaman', draft: 'Eslatib qo\'y: ' },
      { icon: Newspaper, tone: 'green', title: 'Kunlik yangiliklar', sub: 'Qiziqishlaringiz bo\'yicha', skill: 'briefing' },
      { icon: Languages, tone: 'cyan', title: 'Tarjima', sub: "O'zbek, rus, ingliz va boshqa tillar", draft: 'Tarjima qil: ' },
    ],
  },
  {
    title: 'Yaratish',
    items: [
      { icon: Monitor, tone: 'indigo', title: 'Sayt yasash', sub: 'Biznesingiz uchun bir sahifali sayt', badge: 'YANGI', draft: 'Menga bir sahifali sayt yasab ber: ' },
      { icon: Presentation, tone: 'yellow', title: 'Taqdimot', sub: 'Slaydlar bir necha daqiqada', draft: 'Shu mavzuda taqdimot tayyorla: ' },
      { icon: Bot, tone: 'green', title: 'Telegram bot', sub: "Do'koningiz yoki kanalingiz uchun", screen: 'projects' },
      { icon: Palette, tone: 'pink', title: 'Rasm chizish', sub: 'Matndan rasm', create: 'image' },
      { icon: Clapperboard, tone: 'violet', title: 'Video yaratish', sub: '5 soniyalik video', create: 'video' },
    ],
  },
  {
    title: 'Ish va o\'qish',
    items: [
      { icon: PenLine, tone: 'gray', title: 'Post yozish', sub: 'Instagram va Telegram uchun', draft: 'Shu mavzuda post yozib ber: ' },
      { icon: Mail, tone: 'blue', title: 'Rasmiy xat', sub: 'Ariza, xat, rezyume', draft: 'Menga rasmiy xat yozib ber: ' },
      { icon: Lightbulb, tone: 'yellow', title: "Biznes g'oya", sub: 'Tahlil va reja', draft: "Shu biznes g'oyani tahlil qil: " },
      { icon: GraduationCap, tone: 'cyan', title: 'Ingliz tili mashqi', sub: 'Suhbat orqali o\'rganing', draft: 'Keling, ingliz tilida suhbatlashamiz. Xatolarimni tuzatib bor.' },
    ],
  },
  {
    title: 'Moliya',
    items: [
      { icon: Banknote, tone: 'green', title: 'Valyuta kursi', sub: 'Har tong yuboraman', skill: 'rates' },
      { icon: Bitcoin, tone: 'orange', title: 'Kripto narxlari', sub: 'BTC, ETH, TON hozir', draft: 'BTC, ETH va TON hozirgi narxi qancha?' },
    ],
  },
  {
    title: "Ko'ngilochar",
    items: [
      { icon: Telescope, tone: 'violet', title: 'Kunlik bashorat', sub: 'O\'yin uchun, jiddiy emas', draft: 'Bugun uchun hazil aralash qisqa kunlik bashorat ayt.' },
      { icon: Cake, tone: 'pink', title: "Tug'ilgan kun tabrigi", sub: 'Do\'stingiz uchun', draft: "Do'stimga tug'ilgan kun tabrigi yozib ber, ismi: " },
      { icon: UtensilsCrossed, tone: 'orange', title: 'Retsept', sub: 'Uyda bor mahsulotlardan', draft: 'Uyda shular bor, nima pishirsam bo\'ladi: ' },
    ],
  },
]

export default function Explore({ me, openChat, push }) {
  const [done, setDone] = useState({})

  const run = async (item) => {
    if (item.screen) return push(item.screen)
    if (item.create) return push('create', { kind: item.create })
    if (item.skill) {
      const s = SKILLS.find((x) => x.key === item.skill)
      try {
        await api('/api/reminders', { method: 'POST', body: skillBody(s) })
        haptic('medium')
        setDone((d) => ({ ...d, [item.skill]: true }))
        toast(`«${s.title}» yoqildi. Birinchi xabar: ${s.time === 'next-hour' ? 'bir soatdan keyin' : s.time}`, 'success')
      } catch (e) { toast(e.message, 'error') }
      return
    }
    openChat(item.draft)
  }

  return (
    <div className="page">
      <h1 className="page-title">Imkoniyatlar</h1>
      {SECTIONS.map((sec) => (
        <Group key={sec.title} title={sec.title}>
          {sec.items.map((it) => (
            <Cell key={it.title} icon={<Icon as={it.icon} tone={it.tone} />} title={it.title} badge={it.badge}
                  subtitle={it.sub} onClick={() => run(it)}
                  right={it.create && !ready(me, it.create) ? <Soon /> : it.skill ? <span className={`plus ${done[it.skill] ? 'on' : ''}`}>{done[it.skill] ? <Check size={16} strokeWidth={3} /> : <Plus size={18} />}</span> : undefined} />
          ))}
        </Group>
      ))}
    </div>
  )
}
