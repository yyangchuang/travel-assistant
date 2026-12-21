const DEFAULT_BASE = 'https://www.ycang-life.com/travel/api'

function baseUrl() {
  try {
    const app = getApp()
    if (app && app.globalData && app.globalData.baseUrl) return app.globalData.baseUrl
  } catch (e) {}
  return DEFAULT_BASE
}

function token() {
  try {
    const app = getApp()
    if (app && app.globalData && app.globalData.token) return app.globalData.token
  } catch (e) {}
  const auth = wx.getStorageSync('auth') || {}
  return auth.token || ''
}

// 401 统一清理登录态，页面上的登录入口会重新出现
function clearAuth() {
  wx.removeStorageSync('auth')
  try {
    const app = getApp()
    if (app && app.globalData) {
      app.globalData.token = ''
      app.globalData.logged = false
      app.globalData.userId = ''
      app.globalData.openid = ''
      app.globalData.prefs = {}
    }
  } catch (e) {}
}

function request(path, options) {
  const opts = options || {}
  const header = Object.assign({ 'Content-Type': 'application/json' }, opts.header || {})
  const tk = token()
  if (tk && !header.Authorization) header.Authorization = 'Bearer ' + tk

  return new Promise((resolve, reject) => {
    wx.request({
      url: baseUrl() + path,
      method: opts.method || 'GET',
      data: opts.data || {},
      timeout: opts.timeout || 60000,
      header,
      success(res) {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data)
          return
        }
        if (res.statusCode === 401) {
          clearAuth()
          reject({ statusCode: 401, message: '登录已过期，请重新登录', unauthorized: true })
          return
        }
        const body = res.data || {}
        const detail = typeof body.detail === 'string' ? body.detail : body.message
        reject({ statusCode: res.statusCode, message: detail || '请求失败（' + res.statusCode + '）' })
      },
      fail(err) {
        reject({ statusCode: 0, message: (err && err.errMsg) || '网络不可用' })
      }
    })
  })
}

function query(params) {
  const parts = []
  Object.keys(params || {}).forEach((key) => {
    const value = params[key]
    if (value !== undefined && value !== null && value !== '') {
      parts.push(encodeURIComponent(key) + '=' + encodeURIComponent(value))
    }
  })
  return parts.length ? '?' + parts.join('&') : ''
}

module.exports = {
  baseUrl,
  token,
  request,
  chat(payload) {
    return request('/chat', { method: 'POST', data: payload, timeout: 90000 })
  },
  trips(params) {
    return request('/trips' + query(params))
  },
  trip(id) {
    return request('/trips/' + id)
  },
  deleteTrip(id) {
    return request('/trips/' + id, { method: 'DELETE' })
  },
  mapPoints(payload) {
    return request('/map/points', { method: 'POST', data: payload })
  },
  weather(city, days) {
    return request('/weather' + query({ city, days: days || 3 }))
  },
  poi(city, params) {
    return request('/poi/search' + query(Object.assign({ city }, params || {})))
  },
  login(payload) {
    return request('/users/login', { method: 'POST', data: payload })
  },
  me() {
    return request('/users/me')
  },
  updatePrefs(payload) {
    return request('/users/me', { method: 'PATCH', data: payload })
  }
}