Component({
  data: {
    active: 0,
    list: [
      { path: '/pages/index/index', text: '首页', icon: 'home' },
      { path: '/pages/chat/chat', text: '对话', icon: 'chat' },
      { path: '/pages/profile/profile', text: '我的', icon: 'me' }
    ]
  },

  methods: {
    onTap(e) {
      const i = e.currentTarget.dataset.i
      if (i === this.data.active) return
      this.setData({ active: i })
      wx.switchTab({ url: this.data.list[i].path })
    }
  }
})