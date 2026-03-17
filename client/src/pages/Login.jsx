import { useState }      from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth }       from '../context/AuthContext'

export default function Login() {
  const { login }   = useAuth()
  const navigate    = useNavigate()
  const [form, setForm]   = useState({ email: '', password: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleChange = e =>
    setForm(f => ({ ...f, [e.target.name]: e.target.value }))

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(form.email, form.password)
      navigate('/dashboard')
    } catch (err) {
      setError(err.response?.data?.error || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      minHeight      : '100vh',
      display        : 'flex',
      alignItems     : 'center',
      justifyContent : 'center',
      background     : '#f9f9f7',
    }}>
      <div style={{
        background   : '#fff',
        border       : '0.5px solid #e5e5e0',
        borderRadius : '16px',
        padding      : '40px',
        width        : '100%',
        maxWidth     : '380px',
      }}>

        {/* Logo */}
        <div style={{ textAlign: 'center', marginBottom: '28px' }}>
          <div style={{
            width           : '44px',
            height          : '44px',
            borderRadius    : '12px',
            background      : '#7F77DD',
            display         : 'flex',
            alignItems      : 'center',
            justifyContent  : 'center',
            color           : '#fff',
            fontSize        : '20px',
            fontWeight      : '700',
            margin          : '0 auto 12px',
          }}>C</div>
          <h1 style={{ fontSize: '18px', fontWeight: '600', margin: '0 0 4px' }}>
            Welcome back
          </h1>
          <p style={{ fontSize: '13px', color: '#888', margin: 0 }}>
            Sign in to your ANITS account
          </p>
        </div>

        {error && (
          <div style={{
            padding      : '10px 12px',
            borderRadius : '8px',
            background   : '#FCEBEB',
            color        : '#A32D2D',
            fontSize     : '13px',
            marginBottom : '16px',
          }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {[
            { name: 'email',    label: 'Email',    type: 'email',    placeholder: 'sidhu@anits.edu.in' },
            { name: 'password', label: 'Password', type: 'password', placeholder: '••••••••' },
          ].map(field => (
            <div key={field.name}>
              <label style={{ fontSize: '12px', fontWeight: '500', color: '#444', display: 'block', marginBottom: '6px' }}>
                {field.label}
              </label>
              <input
                type        = {field.type}
                name        = {field.name}
                value       = {form[field.name]}
                onChange    = {handleChange}
                placeholder = {field.placeholder}
                required
                style={{
                  width        : '100%',
                  padding      : '9px 12px',
                  borderRadius : '8px',
                  border       : '0.5px solid #e5e5e0',
                  fontSize     : '14px',
                  outline      : 'none',
                  boxSizing    : 'border-box',
                }}
              />
            </div>
          ))}

          <button
            type    = "submit"
            disabled= {loading}
            style={{
              padding      : '10px',
              borderRadius : '8px',
              border       : 'none',
              background   : loading ? '#ccc' : '#7F77DD',
              color        : '#fff',
              fontWeight   : '600',
              fontSize     : '14px',
              cursor       : loading ? 'not-allowed' : 'pointer',
              marginTop    : '4px',
            }}
          >
            {loading ? 'Signing in...' : 'Sign in'}
          </button>
        </form>

        <p style={{ textAlign: 'center', fontSize: '13px', color: '#888', marginTop: '20px' }}>
          No account?{' '}
          <Link to="/register" style={{ color: '#7F77DD', fontWeight: '500', textDecoration: 'none' }}>
            Register
          </Link>
        </p>
      </div>
    </div>
  )
}