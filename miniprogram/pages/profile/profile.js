const app = getApp()
const api = require('../../utils/api')

const ALL_PREFS = ['人文', '自然', '美食', '购物', '摄影', '亲子', '慢节奏']

function buildPrefs(tags) {
  return ALL_PREFS.map((k) => ({ k, on: tags.indexOf(k) >= 0 }))
}

function pad(n) {
  return n < 10 ? '0' + n : String(n)
}

Page({
  data: {
    st: 44,
    winH: 0,
    notify: true,
    logged: false,
    logging: false,
    avatarText: '游',
    nickname: '游客',
    subText: '未登录 · 行程仅保存在本机',
    stats: [
      { n: '00', l: '旅程' },
      { n: '00', l: '城市' },
      { n: '00', l: '天数' }
    ],
    prefs: buildPrefs(['人文', '自然', '慢节奏'])
  },

  onLoad() {
    this.setData({ st: app.globalData.st, winH: app.winHeight() })
  },

  onShow() {
    this.setData({ winH: app.winHeight() })
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ active: 2 })
    }
    this.syncAuth()
    this.loadStats()
  },

  syncAuth() {
    const logged = !!app.globalData.logged
    const openid = app.globalData.openid || ''
    const prefs = app.globalData.prefs || {}
    const tags = prefs.tags || (logged ? ['人文', '自然', '慢节奏'] : ['人文', '自然', '慢节奏'])

    this.setData({
      logged,
      avatarText: logged ? '微' : '游',
      nickname: logged ? '微信用户' : '游客',
      subText: logged ? 'ID · ' + openid.slice(-6).toUpperCase() : '未登录 · 行程仅保存在本机',
      prefs: buildPrefs(tags)
    })

    if (!logged) return
    app.refreshUser().then((user) => {
      if (!user) return
      const nextTags = (user.prefs || {}).tags || tags
      this.setData({
        avatarText: (user.nickname || '微').slice(0, 1),
        nickname: user.nickname || '微信用户',
        prefs: buildPrefs(nextTags)
      })
    })
  },

  onLogin() {
    if (this.data.logging) return
    this.setData({ logging: true })
    app.login().then(() => {
      this.setData({ logging: false })
      this.syncAuth()
      this.loadStats()
      wx.showToast({ title: '登录成功', icon: 'success' })
    }).catch((err) => {
      this.setData({ logging: false })
      wx.showModal({
        title: '登录失败',
        content: (err.message || '未知错误') + '\n\n请确认后端 .env 已配置 WX_APPID / WX_SECRET，并在开发者工具勾选「不校验合法域名」。',
        showCancel: false
      })
    })
  },

  onLogout() {
    wx.showModal({
      title: '退出登录',
      content: '退出后行程仍保存在服务器，重新登录可找回。',
      success: (res) => {
        if (!res.confirm) return
        app.logout()
        this.syncAuth()
        this.loadStats()
        wx.showToast({ title: '已退出', icon: 'none' })
      }
    })
  },

  loadStats() {
    if (!app.globalData.token) {
      this.setData({
        stats: [
          { n: '00', l: '旅程' },
          { n: '00', l: '城市' },
          { n: '00', l: '天数' }
        ]
      })
      return
    }
    api.trips({ limit: 50 }).then((res) => {
      const items = res.items || []
      const cities = {}
      let days = 0
      items.forEach((t) => {
        cities[t.destination] = true
        days += t.days || 0
      })
      this.setData({
        stats: [
          { n: pad(items.length), l: '旅程' },
          { n: pad(Object.keys(cities).length), l: '城市' },
          { n: pad(days), l: '天数' }
        ]
      })
    }).catch(() => {})
  },

  togglePref(e) {
    const i = Number(e.currentTarget.dataset.i)
    const prefs = this.data.prefs.map((p, index) => (
      index === i ? { k: p.k, on: !p.on } : p
    ))
    const tags = prefs.filter((p) => p.on).map((p) => p.k)
    this.setData({ prefs })

    if (!app.globalData.logged) {
      wx.showToast({ title: '登录后可保存偏好', icon: 'none' })
      return
    }
    api.updatePrefs({ prefs: { tags } }).then(() => {
      app.globalData.prefs = Object.assign({}, app.globalData.prefs, { tags })
    }).catch((err) => {
      wx.showToast({ title: '偏好保存失败：' + (err.message || ''), icon: 'none' })
    })
  },

  onNotify(e) {
    this.setData({ notify: e.detail.value })
  },

  onItem(e) {
    const k = e.currentTarget.dataset.k
    if (k === 'cache') {
      wx.clearStorageSync()
      app.logout()
      this.syncAuth()
      this.setData({ prefs: buildPrefs(['人文', '自然', '慢节奏']) })
      wx.showToast({ title: '本地缓存已清理', icon: 'none' })
      return
    }
    if (k === 'privacy') {
      wx.navigateTo({ url: '/pages/privacy/privacy' })
      return
    }
    const map = {
      account: this.data.logged ? '已通过微信登录' : '请先使用微信一键登录',
      dark: '深色模式已默认开启',
      about: '旅游助手 v1.0.0 · DeepSeek 驱动'
    }
    wx.showToast({ title: map[k] || '', icon: 'none' })
  },

  edit() {
    if (!app.globalData.logged) {
      wx.showToast({ title: '登录后可编辑资料', icon: 'none' })
      return
    }
    wx.showModal({
      title: '修改昵称',
      editable: true,
      placeholderText: '输入昵称',
      success: (res) => {
        if (!res.confirm) return
        const nickname = (res.content || '').trim()
        if (!nickname) return
        api.updatePrefs({ nickname }).then(() => {
          this.setData({ nickname, avatarText: nickname.slice(0, 1) })
          wx.showToast({ title: '已保存', icon: 'success' })
        }).catch((err) => {
          wx.showToast({ title: '保存失败：' + (err.message || ''), icon: 'none' })
        })
      }
    })
  }
})