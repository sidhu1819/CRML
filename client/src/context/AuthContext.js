import { createContext, useContext, useState, useEffect } from 'react'
import { authAPI } from '../api'

const AuthContext = createContext(null)

export const AuthProvider = ({ children }) => {
  const [student, setStudent] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const stored = localStorage.getItem('student')
    const token  = localStorage.getItem('token')
    if (stored && token) {
      setStudent(JSON.parse(stored))
    }
    setLoading(false)
  }, [])

  const login = async (email, password) => {
    const res = await authAPI.login({ email, password })
    localStorage.setItem('token',   res.data.token)
    localStorage.setItem('student', JSON.stringify(res.data))
    setStudent(res.data)
    return res.data
  }

  const register = async (formData) => {
    const res = await authAPI.register(formData)
    localStorage.setItem('token',   res.data.token)
    localStorage.setItem('student', JSON.stringify(res.data))
    setStudent(res.data)
    return res.data
  }

  const logout = () => {
    localStorage.removeItem('token')
    localStorage.removeItem('student')
    setStudent(null)
  }

  return (
    <AuthContext.Provider value={{ student, login, register, logout, loading }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)