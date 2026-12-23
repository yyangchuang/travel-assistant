const app = getApp()
const api = require('../../utils/api')

function distanceKm(a, b) {
  const R = 6371
  const rad = Math.PI / 180
  const dLat = (b.lat - a.lat) * rad
  const dLng = (b.lng - a.lng) * rad
  const h = Math.pow(Math.sin(dLat / 2), 2) +
    Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.pow(Math.sin(dLng / 2), 2)
  return 2 * R * Math.asin(Math.sqrt(h))
}

function modeBy(km) {
  if (km <= 1.5) return '步行 ' + Math.max(3, Math.round(km * 12)) + ' 分'
  if (km <= 8) return '打车 ' + Math.max(6, Math.round(km * 3)) + ' 分'
  return '城际/地铁'
}

Page({
  data: {
    st: 44,
    winH: 0,
    active: 0,
    pois: [],
    navSub: '',
    badgeText: '',
    sheetTitle: '',
    sheetSub: ''
  },

  onLoad() {
    this.setData({ st: app.globalData.st, winH: app.winHeight() })
    this.card = wx.getStorageSync('activeCard') || null
    this.loadPoints()
  },

  onShow() {
    this.setData({ winH: app.winHeight() })
  },

  loadPoints() {
    const payload = {}
    if (this.card) payload.card = this.card
    api.mapPoints(payload).then((res) => {
      this.render(res.points || [], this.card)
    }).catch((err) => {
      wx.showToast({ title: '地图点加载失败：' + (err.message || ''), icon: 'none' })
    })
  },

  render(points, card) {
    if (!points.length) {
      this.setData({ pois: [], navSub: '暂无地点', badgeText: '暂无地点', sheetTitle: '还没有行程', sheetSub: '' })
      return
    }

    const timeMap = {}
    let firstLabel = 'D1'
    let totalKm = 0
    if (card && card.days) {
      firstLabel = card.days[0].label || 'D1'
      card.days.forEach((d) => {
        (d.items || []).forEach((item) => { timeMap[item.name] = item.time })
      })
    }

    const lats = points.map((p) => p.lat)
    const lngs = points.map((p) => p.lng)
    const minLat = Math.min.apply(null, lats)
    const maxLat = Math.max.apply(null, lats)
    const minLng = Math.min.apply(null, lngs)
    const maxLng = Math.max.apply(null, lngs)
    const spanLat = Math.max(maxLat - minLat, 0.01)
    const spanLng = Math.max(maxLng - minLng, 0.01)

    const pois = points.map((p, index) => {
      const prev = index > 0 ? points[index - 1] : null
      const km = prev ? distanceKm(prev, p) : 0
      if (prev) totalKm += km
      return {
        name: p.name,
        x: Math.round((10 + ((p.lng - minLng) / spanLng) * 78) * 10) / 10,
        y: Math.round((88 - ((p.lat - minLat) / spanLat) * 74) * 10) / 10,
        time: timeMap[p.name] || '',
        stay: '—',
        far: prev ? km.toFixed(1) + 'km' : '起点',
        mode: prev ? modeBy(km) : 'START',
        tone: ['blue', 'green', 'amber', 'red'][index % 4]
      }
    })

    this.setData({
      pois,
      active: 0,
      navSub: firstLabel + ' · ' + pois.length + ' STOPS',
      badgeText: firstLabel + ' · ' + pois.length + ' 个地点 · ' + totalKm.toFixed(1) + ' KM',
      sheetTitle: firstLabel + ' · ' + ((card && card.title) || '行程') + '路线',
      sheetSub: '共 ' + pois.length + ' 站 · 约 ' + totalKm.toFixed(1) + ' km'
    })
  },

  selectPoi(e) {
    this.setData({ active: Number(e.currentTarget.dataset.i) })
  },

  locate() {
    wx.showToast({ title: '已按行程点位定位到城市中心', icon: 'none' })
  },

  onLayer() {
    const poi = this.data.pois[this.data.active]
    if (!poi) {
      wx.showToast({ title: '还没有可展示的地点', icon: 'none' })
      return
    }
    wx.showToast({ title: poi.name + ' · ' + poi.mode, icon: 'none' })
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