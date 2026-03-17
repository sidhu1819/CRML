import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth }                   from './context/AuthContext'
import Dashboard                                   from './pages/Dashboard'
import Login                                       from './pages/Login'
import Register                                    from './pages/Register'

function PrivateRoute({ children }) {
  const { student, loading } = useAuth()
  if (loading) return null
  return student ? children : <Navigate to="/login" replace />
}

function PublicRoute({ children }) {
  const { student, loading } = useAuth()
  if (loading) return null
  return student ? <Navigate to="/dashboard" replace /> : children
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/login"    element={<PublicRoute><Login    /></PublicRoute>} />
          <Route path="/register" element={<PublicRoute><Register /></PublicRoute>} />
          <Route path="/dashboard" element={<PrivateRoute><Dashboard /></PrivateRoute>} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}