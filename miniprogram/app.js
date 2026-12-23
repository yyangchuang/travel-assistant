const api = require('./utils/api')

App({
  globalData: {
    st: 44,
    winH: 0,
    // 线上：同域名按路径前缀分流；本地调试改回 http://192.168.1.26:8000/api
    baseUrl: 'https://www.ycang-life.com/travel/api',
    openid: '',
    userId: '',
    token: '',
    prefs: {},
    logged: false
  },

  onLaunch() {
    let info = null
    try {
      info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync()
    } catch (e) {
      info = null
    }
    this.globalData.st = (info && info.statusBarHeight) || 44
    this.globalData.winH = (info && info.windowHeight) || 0
    this.restoreAuth()
  },

  // 真机上 100vh 会按键盘弹起后的视口计算且不恢复，统一用 windowHeight 兜底
  winHeight() {
    let info = null
    try {
      info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync()
    } catch (e) {
      info = null
    }
    if (info && info.windowHeight) this.globalData.winH = info.windowHeight
    return this.globalData.winH
  },

  restoreAuth() {
    const auth = wx.getStorageSync('auth')
    if (!auth || !auth.token) return
    this.globalData.token = auth.token
    this.globalData.openid = auth.openid || ''
    this.globalData.userId = auth.user_id || ''
    this.globalData.logged = true
    this.refreshUser()
  },

  persistAuth() {
    wx.setStorageSync('auth', {
      token: this.globalData.token,
      user_id: this.globalData.userId,
      openid: this.globalData.openid
    })
  },

  refreshUser() {
    if (!this.globalData.token) return Promise.resolve(null)
    return api.me().then((user) => {
      this.globalData.userId = user.id
      this.globalData.openid = user.openid || ''
      this.globalData.prefs = user.prefs || {}
      this.persistAuth()
      return user
    }).catch(() => {
      // token 失效或后端不可用：保留本地状态，由 401 统一清理
      return null
    })
  },

  // 微信一键登录：wx.login 拿 code → 后端换 openid 并签发 token
  login() {
    return new Promise((resolve, reject) => {
      wx.login({
        success: (res) => {
          if (!res.code) {
            reject({ message: '微信未返回登录 code' })
            return
          }
          api.login({ code: res.code }).then((data) => {
            const user = (data && data.user) || {}
            this.globalData.token = (data && data.access_token) || ''
            this.globalData.userId = user.id || ''
            this.globalData.openid = user.openid || ''
            this.globalData.prefs = user.prefs || {}
            this.globalData.logged = !!this.globalData.token
            this.persistAuth()
            resolve(user)
          }).catch(reject)
        },
        fail: () => {
          reject({ message: '微信登录调用失败' })
        }
      })
    })
  },

  logout() {
    wx.removeStorageSync('auth')
    this.globalData.openid = ''
    this.globalData.userId = ''
    this.globalData.token = ''
    this.globalData.prefs = {}
    this.globalData.logged = false
  }
})