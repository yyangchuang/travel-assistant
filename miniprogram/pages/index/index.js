const app = getApp()
const api = require('../../utils/api')

function greeting() {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 11) return '早上好'
  if (hour < 14) return '中午好'
  if (hour < 19) return '下午好'
  return '晚上好'
}

function shortDate(value) {
  if (!value) return ''
  const d = new Date(value)
  if (isNaN(d.getTime())) return ''
  return (d.getMonth() + 1) + '/' + d.getDate()
}

function toItem(trip, index) {
  const tones = ['t-blue', 't-green', 't-ink']
  const metaParts = []
  if (trip.days) metaParts.push(trip.days + ' 天')
  if (trip.people) metaParts.push(trip.people + ' 人')
  const dateText = trip.start_date
    ? trip.start_date.replace(/-/g, '/').slice(5)
    : shortDate(trip.created_at)
  if (dateText) metaParts.push(dateText)

  return {
    id: trip.id,
    initial: (trip.destination || '行').slice(0, 1),
    tone: tones[index % tones.length],
    title: trip.title,
    meta: metaParts.join(' · '),
    tag: trip.status === 'draft' ? '草稿' : '已保存',
    tagTone: trip.status === 'draft' ? 'tag-blue' : 'tag-mute'
  }
}

Page({
  data: {
    st: 44,
    winH: 0,
    greet: greeting(),
    greetExtra: '',
    entries: [
      { id: 'trip', tone: 'blue', title: '行程规划', desc: '一句话生成逐日行程' },
      { id: 'spot', tone: 'green', title: '景点推荐', desc: '人文 · 自然 · 小众' },
      { id: 'weather', tone: 'amber', title: '天气查询', desc: '逐日天气与穿衣建议' },
      { id: 'trans', tone: 'red', title: '实时翻译', desc: '途中对话即拍即译' }
    ],
    trips: []
  },

  onLoad() {
    this.setData({ st: app.globalData.st, winH: app.winHeight() })
  },

  onShow() {
    this.setData({ winH: app.winHeight() })
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ active: 0 })
    }
    this.setData({ greet: greeting() })
    this.loadTrips()
  },

  loadTrips() {
    if (!app.globalData.token) {
      this.setData({ trips: [], greetExtra: '' })
      return
    }
    api.trips({ limit: 5 }).then((res) => {
      const list = (res.items || []).map(toItem)
      this.setData({ trips: list })
      if (list.length) {
        this.loadWeather(list[0].id)
      }
    }).catch((err) => {
      wx.showToast({ title: '行程加载失败：' + (err.message || ''), icon: 'none' })
    })
  },

  loadWeather(tripId) {
    const trip = this.data.trips.find((t) => t.id === tripId)
    if (!trip) return
    const city = (trip.title || '').split(' · ')[0]
    if (!city) return
    api.weather(city, 1).then((res) => {
      const day = (res.days || [])[0]
      this.setData({
        greetExtra: city + ' ' + (day ? day.temp_high + '°' : '')
      })
    }).catch(() => {})
  },

  goChat() {
    wx.switchTab({ url: '/pages/chat/chat' })
  },

  onEntry(e) {
    const id = e.currentTarget.dataset.id
    const map = {
      trip: '在对话里说目的地和天数',
      spot: '在对话里告诉我偏好，我来推荐',
      weather: '在对话里问「成都这周天气」',
      trans: '在对话里粘贴要翻译的句子'
    }
    wx.showToast({ title: map[id] || '已打开行程助手', icon: 'none' })
    setTimeout(() => {
      wx.switchTab({ url: '/pages/chat/chat' })
    }, 520)
  },

  openDetail(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    wx.setStorageSync('activeTripId', id)
    wx.removeStorageSync('activeCard')
    wx.navigateTo({ url: '/pages/detail/detail?id=' + id })
  }
})