import axios from 'axios'

const API = axios.create({
  baseURL : process.env.REACT_APP_API_URL || 'http://localhost:5000/api',
})

// Attach JWT token to every request automatically
API.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// If token expires, clear storage and redirect to login
API.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('student')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

export const authAPI = {
  register : (data) => API.post('/auth/register', data),
  login    : (data) => API.post('/auth/login',    data),
  me       : ()     => API.get('/auth/me'),
}

export const recommendAPI = {
  getRecommendations : (top_n = 10) =>
    API.post('/recommend', { top_n }),
  guestRecommend     : (data)       =>
    API.post('/recommend/guest', data),
  submitRating       : (course_id, rating) =>
    API.post('/recommend/rate', { course_id, rating }),
  getHistory         : ()           =>
    API.get('/recommend/history'),
  mlHealth           : ()           =>
    API.get('/recommend/ml-health'),
}

export const coursesAPI = {
  browse      : (params) => API.get('/courses',            { params }),
  getTop      : (params) => API.get('/courses/top',        { params }),
  getDetail   : (id)     => API.get(`/courses/${id}`),
  leaderboard : ()       => API.get('/courses/stats/leaderboard'),
}

export default API