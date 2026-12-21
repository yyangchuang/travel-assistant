const DEFAULT_BASE = 'https://www.ycang-life.com/travel/api'

function baseUrl() {
  try {
    const app = getApp()
    if (app && app.globalData && app.globalData.baseUrl) return app.globalData.baseUrl
  } catch (e) {}
  return DEFAULT_BASE
}

function request(path, options) {
  const opts = options || {}
  return new Promise((resolve, reject) => {
    wx.request({
      url: baseUrl() + path,
      method: opts.method || 'GET',
      data: opts.data || {},
      timeout: opts.timeout || 60000,
      header: Object.assign({ 'Content-Type': 'application/json' }, opts.header || {}),
      success(res) {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data)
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
  me(openid) {
    return request('/users/me', { header: { 'X-Openid': openid } })
  },
  updatePrefs(openid, payload) {
    return request('/users/me', { method: 'PATCH', data: payload, header: { 'X-Openid': openid } })
  }
}