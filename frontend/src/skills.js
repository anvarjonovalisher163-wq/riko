import { Banknote, Droplets, Moon, Sparkles, Sun } from 'lucide-react'

// Ready-made routines: one tap creates a recurring reminder that Riko runs itself.
export const SKILLS = [
  {
    key: 'briefing', mood: 'coffee', icon: Sun, tone: 'yellow', title: 'Kunlik brifing', saves: 'har tong 15 daqiqa tejaydi',
    tag: 'Samaradorlik', time: '08:00', repeat: 'daily', mode: 'agent',
    text: "Kunlik brifing: Toshkentdagi bugungi ob-havo, dollar va rubl kursi (so'mda) hamda O'zbekistondagi 3 ta muhim yangilik. Qisqa yoz.",
  },
  {
    key: 'rates', mood: 'analytics', icon: Banknote, tone: 'green', title: 'Valyuta va kripto kursi', saves: 'har tong',
    tag: 'Moliya', time: '09:00', repeat: 'daily', mode: 'agent',
    text: "USD, EUR, RUB kurslari so'mga nisbatan (Markaziy bank) va BTC, TON narxi dollarda. Faqat raqamlar, qisqa.",
  },
  {
    key: 'motivation', mood: 'idea', icon: Sparkles, tone: 'orange', title: 'Kunlik motivatsiya', saves: 'haftasiga 40 daqiqa',
    tag: 'Kayfiyat', time: '09:30', repeat: 'daily', mode: 'agent',
    text: 'Bugun uchun qisqa motivatsion fikr va bajarsa bo\'ladigan bitta kichik maqsad yoz.',
  },
  {
    key: 'water', mood: 'hot_drink', icon: Droplets, tone: 'cyan', title: 'Suv ichish', saves: 'har 2 soatda eslatadi',
    tag: "Sog'liq", time: 'next-hour', repeat: 'interval', interval: 120, mode: 'text',
    text: "💧 Suv ichish vaqti! Bir stakan suv iching.",
  },
  {
    key: 'evening', mood: 'sleep', icon: Moon, tone: 'violet', title: "Kun qanday o'tdi?", saves: 'har kechqurun',
    tag: 'Kundalik', time: '21:00', repeat: 'daily', mode: 'agent',
    text: "Foydalanuvchidan bugungi kuni qanday o'tganini iliq, qisqa savol bilan so'ra va javobni shu chatga yozishini taklif qil.",
  },
]

function pad(n) { return String(n).padStart(2, '0') }

/** First run in the user's local time: today at HH:MM, or tomorrow if that has passed. */
export function firstRun(skill) {
  const now = new Date()
  let d = new Date(now)
  if (skill.time === 'next-hour') {
    d.setHours(now.getHours() + 1, 0, 0, 0)
  } else {
    const [h, m] = skill.time.split(':').map(Number)
    d.setHours(h, m, 0, 0)
    if (d <= now) d = new Date(d.getTime() + 86400000)
  }
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function skillBody(skill) {
  return {
    text: skill.text, mode: skill.mode, repeat: skill.repeat,
    interval_minutes: skill.interval || null, first_run_local: firstRun(skill),
  }
}
