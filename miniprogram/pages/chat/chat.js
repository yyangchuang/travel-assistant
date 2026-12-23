const app = getApp()
const api = require('../../utils/api')

let seq = 0

function mid() {
  seq += 1
  return 'm' + seq + '_' + Date.now().toString(36)
}

Page({
  data: {
    st: 44,
    winH: 0,
    anchor: '',
    draft: '',
    sending: false,
    ctxText: 'CTX · 等待输入目的地',
    messages: []
  },

  onLoad() {
    this.setData({ st: app.globalData.st, winH: app.winHeight() })
    this.conversationId = wx.getStorageSync('conversationId') || ''
    if (this.data.messages.length === 0) {
      this.resetMessages()
    }
  },

  onShow() {
    this.setData({ winH: app.winHeight() })
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ active: 1 })
    }
    this.scrollEnd()
  },

  resetMessages() {
    this.setData({
      sending: false,
      draft: '',
      ctxText: this.conversationId ? this.data.ctxText : 'CTX · 等待输入目的地',
      messages: [
        {
          id: mid(),
          type: 'ai',
          text: this.conversationId
            ? '我们继续上次的行程。想改哪一天，或者想看看地图？'
            : '告诉我目的地、天数、同行人数和偏好（人文 / 自然 / 美食），我直接排一版给你。'
        },
        {
          id: mid(),
          type: 'chips',
          items: this.conversationId
            ? ['第 2 天想少走一点', '预算再低一点', '看地图']
            : ['成都 4 天 人文', '预算 3000 以内', '看地图']
        }
      ]
    })
  },

  switchDay(e) {
    const index = Number(e.currentTarget.dataset.i)
    const midKey = e.currentTarget.dataset.mid
    const messages = this.data.messages.map((m) => {
      if (m.id === midKey && m.type === 'card') {
        return Object.assign({}, m, { day: index })
      }
      return m
    })
    this.setData({ messages })
  },

  onInput(e) {
    this.setData({ draft: e.detail.value })
  },

  scrollEnd() {
    this.setData({ anchor: this.data.anchor === 'anchorA' ? 'anchorB' : 'anchorA' })
  },

  onSend() {
    if (!this.ensureLogin()) return
    const text = (this.data.draft || '').trim()
    if (!text) {
      wx.showToast({ title: '先说说你想怎么改', icon: 'none' })
      return
    }
    this.sendText(text)
  },

  ensureLogin() {
    if (app.globalData.token) return true
    wx.showModal({
      title: '需要登录',
      content: '对话生成行程、保存记录需要先登录，登录后行程会同步到「我的」。',
      confirmText: '去登录',
      success: (res) => {
        if (res.confirm) wx.switchTab({ url: '/pages/profile/profile' })
      }
    })
    return false
  },

  sendText(text) {
    if (this.data.sending) return
    if (!this.ensureLogin()) return

    const typingId = mid()
    const messages = this.data.messages
      .concat([{ id: mid(), type: 'user', text }])
      .concat([{ id: typingId, type: 'typing' }])

    this.setData({ messages, draft: '', sending: true, anchor: '' }, () => this.scrollEnd())

    const tags = ((app.globalData.prefs || {}).tags || []).filter((t) => (
      ['人文', '自然', '美食', '购物', '摄影', '亲子'].indexOf(t) >= 0
    ))

    api.chat({
      message: text,
      conversation_id: this.conversationId || null,
      prefs: tags.length ? { themes: tags } : null
    }).then((res) => {
      this.conversationId = res.conversation_id
      wx.setStorageSync('conversationId', res.conversation_id)

      const list = this.data.messages.filter((m) => m.id !== typingId)
      if (res.reply) {
        list.push({ id: mid(), type: 'ai', text: res.reply })
      }
      if (res.card) {
        list.push({ id: mid(), type: 'card', card: res.card, day: 0 })
        wx.setStorageSync('activeCard', res.card)
        this.setData({ ctxText: this.describeCard(res.card) })
      }
      if (res.chips && res.chips.length) {
        list.push({ id: mid(), type: 'chips', items: res.chips })
      }

      this.setData({ messages: list, sending: false }, () => this.scrollEnd())
    }).catch((err) => {
      const list = this.data.messages.filter((m) => m.id !== typingId)
      list.push({
        id: mid(),
        type: 'ai',
        text: err.unauthorized
          ? '登录状态已过期，请到「我的」页面重新登录后再试。'
          : '请求没成功：' + (err.message || '网络异常') + '。请稍后重试。'
      })
      this.setData({ messages: list, sending: false }, () => this.scrollEnd())
    })
  },

  describeCard(card) {
    const days = (card.days || []).length
    const sub = card.sub || ''
    const people = (sub.match(/(\d+)\s*人/) || [])[1] || ''
    const title = (card.title || '').split(' · ')
    const city = title[0] || ''
    const theme = title[1] ? title[1].replace(/[一二三四五六七八九十\d]+日$/, '') : ''
    const parts = ['CTX', city, days + ' 天']
    if (theme) parts.push(theme)
    if (people) parts.push(people + ' 人')
    return parts.join(' · ')
  },

  onChip(e) {
    const text = e.currentTarget.dataset.t
    if (text === '看地图') {
      this.openMap()
      return
    }
    this.sendText(text)
  },

  tweak() {
    this.setData({ draft: '第三天想少走一点，换成一个自然景点' })
  },

  openMap() {
    wx.navigateTo({ url: '/pages/map/map' })
  },

  goHome() {
    wx.switchTab({ url: '/pages/index/index' })
  },

  newChat() {
    this.conversationId = ''
    wx.removeStorageSync('conversationId')
    wx.removeStorageSync('activeCard')
    this.resetMessages()
    this.scrollEnd()
  }
})