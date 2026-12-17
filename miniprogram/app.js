const api = require('./utils/api')

App({
  globalData: {
    st: 44,
    // 本地开发：真机预览请改成电脑的局域网 IP（如 http://192.168.1.26:8000/api）
    baseUrl: 'http://192.168.1.26:8000/api',
    openid: '',
    userId: '',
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
    this.restoreAuth()
  },

  restoreAuth() {
    const auth = wx.getStorageSync('auth')
    if (!auth || !auth.openid) return
    this.globalData.openid = auth.openid
    this.globalData.userId = auth.user_id || ''
    this.globalData.logged = true
    this.refreshUser()
  },

  refreshUser() {
    if (!this.globalData.openid) return Promise.resolve(null)
    return api.me(this.globalData.openid).then((user) => {
      this.globalData.userId = user.id
      this.globalData.prefs = user.prefs || {}
      wx.setStorageSync('auth', { openid: user.openid, user_id: user.id })
      return user
    }).catch(() => {
      // 后端不可用时保持本地登录态
      return null
    })
  },

  // 微信一键登录：wx.login 拿 code → 后端 jscode2session 换 openid
  login() {
    return new Promise((resolve, reject) => {
      wx.login({
        success: (res) => {
          if (!res.code) {
            reject({ message: '微信未返回登录 code' })
            return
          }
          api.login({ code: res.code }).then((user) => {
            this.globalData.openid = user.openid
            this.globalData.userId = user.id
            this.globalData.prefs = user.prefs || {}
            this.globalData.logged = true
            wx.setStorageSync('auth', { openid: user.openid, user_id: user.id })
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
    this.globalData.prefs = {}
    this.globalData.logged = false
  }
})