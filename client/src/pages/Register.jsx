import { useState }          from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth }           from '../context/AuthContext'

const BRANCHES   = ['CSE', 'CSE-DS', 'ECE', 'EEE', 'MECH', 'CIVIL', 'IT']
const INTERESTS  = [
  'python', 'machine learning', 'data science', 'web development',
  'deep learning', 'cloud computing', 'cybersecurity',
  'mobile development', 'databases', 'algorithms',
]

export default function Register() {
  const { register } = useAuth()
  const navigate     = useNavigate()
  const [form, setForm] = useState({
    student_id : '',
    name       : '',
    email      : '',
    password   : '',
    branch     : 'CSE',
    cgpa       : '',
    year       : '1',
    interests  : [],
  })
  const [error,   setError]   = useState('')
  const [loading, setLoading] = useState(false)

  const handleChange = e =>
    setForm(f => ({ ...f, [e.target.name]: e.target.value }))

  const toggleInterest = (interest) => {
    setForm(f => ({
      ...f,
      interests: f.interests.includes(interest)
        ? f.interests.filter(i => i !== interest)
        : [...f.interests, interest],
    }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    if (form.interests.length === 0) {
      setError('Select at least one interest')
      return
    }
    setLoading(true)
    try {
      await register({ ...form, cgpa: parseFloat(form.cgpa) })
      navigate('/dashboard')
    } catch (err) {
      setError(err.response?.data?.error || 'Registration failed')
    } finally {
      setLoading(false)
    }
  }

  const inputStyle = {
    width        : '100%',
    padding      : '9px 12px',
    borderRadius : '8px',
    border       : '0.5px solid #e5e5e0',
    fontSize     : '14px',
    outline      : 'none',
    boxSizing    : 'border-box',
  }

  return (
    <div style={{ minHeight: '100vh', background: '#f9f9f7', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '24px' }}>
      <div style={{ background: '#fff', border: '0.5px solid #e5e5e0', borderRadius: '16px', padding: '40px', width: '100%', maxWidth: '440px' }}>

        <div style={{ textAlign: 'center', marginBottom: '28px' }}>
          <h1 style={{ fontSize: '18px', fontWeight: '600', margin: '0 0 4px' }}>Create account</h1>
          <p style={{ fontSize: '13px', color: '#888', margin: 0 }}>Join the ANITS course recommender</p>
        </div>

        {error && (
          <div style={{ padding: '10px 12px', borderRadius: '8px', background: '#FCEBEB', color: '#A32D2D', fontSize: '13px', marginBottom: '16px' }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>

          {/* Text inputs */}
          {[
            { name: 'student_id', label: 'Student ID',  type: 'text',     placeholder: 'ANITS20240001' },
            { name: 'name',       label: 'Full name',   type: 'text',     placeholder: 'Siddhartha Reddy' },
            { name: 'email',      label: 'Email',       type: 'email',    placeholder: 'sidhu@anits.edu.in' },
            { name: 'password',   label: 'Password',    type: 'password', placeholder: 'Min 6 characters' },
            { name: 'cgpa',       label: 'CGPA',        type: 'number',   placeholder: '9.0' },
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
                min         = {field.name === 'cgpa' ? '0' : undefined}
                max         = {field.name === 'cgpa' ? '10' : undefined}
                step        = {field.name === 'cgpa' ? '0.01' : undefined}
                required
                style={inputStyle}
              />
            </div>
          ))}

          {/* Branch + Year row */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
            <div>
              <label style={{ fontSize: '12px', fontWeight: '500', color: '#444', display: 'block', marginBottom: '6px' }}>Branch</label>
              <select name="branch" value={form.branch} onChange={handleChange} style={inputStyle}>
                {BRANCHES.map(b => <option key={b} value={b}>{b}</option>)}
              </select>
            </div>
            <div>
              <label style={{ fontSize: '12px', fontWeight: '500', color: '#444', display: 'block', marginBottom: '6px' }}>Year</label>
              <select name="year" value={form.year} onChange={handleChange} style={inputStyle}>
                {[1,2,3,4].map(y => <option key={y} value={y}>Year {y}</option>)}
              </select>
            </div>
          </div>

          {/* Interests */}
          <div>
            <label style={{ fontSize: '12px', fontWeight: '500', color: '#444', display: 'block', marginBottom: '8px' }}>
              Interests <span style={{ color: '#888', fontWeight: 400 }}>(select all that apply)</span>
            </label>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
              {INTERESTS.map(interest => {
                const active = form.interests.includes(interest)
                return (
                  <button
                    key     = {interest}
                    type    = "button"
                    onClick = {() => toggleInterest(interest)}
                    style={{
                      fontSize     : '12px',
                      padding      : '4px 10px',
                      borderRadius : '99px',
                      border       : `0.5px solid ${active ? '#7F77DD' : '#e5e5e0'}`,
                      background   : active ? '#EEEDFE' : 'transparent',
                      color        : active ? '#534AB7' : '#666',
                      cursor       : 'pointer',
                      fontWeight   : active ? '500' : '400',
                    }}
                  >
                    {interest}
                  </button>
                )
              })}
            </div>
          </div>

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
            {loading ? 'Creating account...' : 'Create account'}
          </button>
        </form>

        <p style={{ textAlign: 'center', fontSize: '13px', color: '#888', marginTop: '20px' }}>
          Already have an account?{' '}
          <Link to="/login" style={{ color: '#7F77DD', fontWeight: '500', textDecoration: 'none' }}>
            Sign in
          </Link>
        </p>
      </div>
    </div>
  )
}