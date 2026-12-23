const app = getApp()
const api = require('../../utils/api')

function toDetail(card) {
  const rawDays = card.days || []
  const days = rawDays.map((d) => ({
    label: d.label,
    date: d.date,
    cond: d.cond,
    temp: d.temp,
    tip: d.tip,
    dist: '—',
    cost: '—',
    items: (d.items || []).map((item) => ({
      no: item.no,
      time: item.time,
      name: item.name,
      tone: item.tone,
      desc: item.desc,
      meta: []
    }))
  }))

  const budget = card.budget || {}
  const parts = (budget.parts || []).map((p) => ({
    k: p.k,
    v: p.v,
    amt: '',
    c: p.c
  }))

  const first = (card.points || [])[0]
  const coordText = first
    ? Math.abs(first.lat).toFixed(2) + '°N · ' + Math.abs(first.lng).toFixed(2) + '°E'
    : 'CHINA'

  const titleParts = (card.title || '').split(' · ')
  const city = titleParts[0] || '行程'
  const theme = titleParts[1] ? titleParts[1].replace(/[一二三四五六七八九十\d]+日$/, '') : ''
  const peopleMatch = (card.sub || '').match(/(\d+)\s*人/)
  const people = peopleMatch ? peopleMatch[1] : ''
  const chips = []
  if (theme) chips.push(theme + '为主')
  chips.push(rawDays.length + ' 天')
  if (people) chips.push(people + ' 人')

  return {
    title: card.title || '我的行程',
    navSub: city + ' · ' + String(rawDays.length).padStart(2, '0') + ' DAYS',
    coordText,
    dayCount: String(rawDays.length).padStart(2, '0'),
    dateRange: (card.sub || '').split(' · ')[0] || '',
    peopleText: people ? people + ' 人' : '',
    budgetTotal: budget.total || '',
    coverChips: chips,
    days,
    budget: {
      total: budget.total || '—',
      range: budget.total || '—',
      parts
    },
    weather: days.map((d, index) => ({
      d: d.date,
      cond: d.cond,
      t: d.temp,
      tip: d.tip,
      tone: ['green', 'amber', 'blue', 'mute'][index % 4]
    })),
    notes: []
  }
}

Page({
  data: {
    st: 44,
    winH: 0,
    tab: 0,
    day: 0,
    tabs: ['行程', '预算', '天气', '笔记'],
    title: '',
    navSub: '',
    coordText: 'CHINA',
    dayCount: '00',
    dateRange: '',
    peopleText: '',
    budgetTotal: '',
    coverChips: [],
    days: [],
    budget: { total: '—', range: '—', parts: [] },
    weather: [],
    notes: []
  },

  onLoad(options) {
    this.setData({ st: app.globalData.st, winH: app.winHeight() })
    this.tripId = (options && options.id) || wx.getStorageSync('activeTripId') || ''

    const cached = wx.getStorageSync('activeCard')
    if (cached && cached.days) {
      this.render(cached)
    }
    if (this.tripId) {
      this.loadTrip(this.tripId)
    } else if (!cached) {
      wx.showToast({ title: '没有可展示的行程，先去对话页生成', icon: 'none' })
    }
  },

  loadTrip(id) {
    api.trip(id).then((trip) => {
      if (trip && trip.card && trip.card.days) {
        this.render(trip.card)
        wx.setStorageSync('activeCard', trip.card)
      }
    }).catch((err) => {
      wx.showToast({ title: '行程加载失败：' + (err.message || ''), icon: 'none' })
    })
  },

  render(card) {
    const data = toDetail(card)
    this.setData(Object.assign({}, data, { day: 0, notes: this.loadNotes(data.days) }))
  },

  loadNotes(days) {
    const saved = wx.getStorageSync('notes_' + (this.tripId || 'local'))
    if (saved && saved.length) return saved
    // 首次打开用每天的第一条安排生成一条待办，后续可自行勾选
    return days.slice(0, 3).map((d, index) => ({
      id: index + 1,
      text: d.items[0] ? d.items[0].name + ' 建议提前确认开放时间与预约' : '确认当天交通',
      done: false,
      time: d.date
    }))
  },

  saveNotes() {
    wx.setStorageSync('notes_' + (this.tripId || 'local'), this.data.notes)
  },

  switchTab(e) {
    this.setData({ tab: Number(e.currentTarget.dataset.i) })
  },

  switchDay(e) {
    this.setData({ day: Number(e.currentTarget.dataset.i) })
  },

  toggleNote(e) {
    const i = Number(e.currentTarget.dataset.i)
    this.setData({ ['notes[' + i + '].done']: !this.data.notes[i].done })
    this.saveNotes()
  },

  addNote() {
    const list = this.data.notes.concat([{ id: Date.now(), text: '新的备忘（点击可改）', done: false, time: '' }])
    this.setData({ notes: list })
    this.saveNotes()
  },

  openMap() {
    wx.navigateTo({ url: '/pages/map/map' })
  },

  continueChat() {
    wx.switchTab({ url: '/pages/chat/chat' })
  },

  onShow() {
    this.setData({ winH: app.winHeight() })
  },

  back() {
    const pages = getCurrentPages()
    if (pages.length > 1) {
      wx.navigateBack()
    } else {
      wx.switchTab({ url: '/pages/index/index' })
    }
  }
})