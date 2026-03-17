import { useAuth } from '../context/AuthContext'
import { useNavigate } from 'react-router-dom'

export default function Navbar() {
  const { student, logout } = useAuth()
  const navigate            = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <nav style={{
      display         : 'flex',
      alignItems      : 'center',
      justifyContent  : 'space-between',
      padding         : '0 24px',
      height          : '56px',
      borderBottom    : '0.5px solid #e5e5e0',
      background      : '#fff',
      position        : 'sticky',
      top             : 0,
      zIndex          : 100,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        <div style={{
          width           : '28px',
          height          : '28px',
          borderRadius    : '8px',
          background      : '#7F77DD',
          display         : 'flex',
          alignItems      : 'center',
          justifyContent  : 'center',
          color           : '#fff',
          fontSize        : '13px',
          fontWeight      : '600',
        }}>C</div>
        <span style={{ fontWeight: '600', fontSize: '15px' }}>
          CourseRec
        </span>
        <span style={{
          fontSize    : '11px',
          padding     : '2px 6px',
          borderRadius: '4px',
          background  : '#EEEDFE',
          color       : '#534AB7',
          fontWeight  : '500',
        }}>ANITS</span>
      </div>

      {student && (
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <span style={{ fontSize: '13px', color: '#666' }}>
            {student.name}
          </span>
          <div style={{
            width           : '32px',
            height          : '32px',
            borderRadius    : '50%',
            background      : '#EEEDFE',
            display         : 'flex',
            alignItems      : 'center',
            justifyContent  : 'center',
            color           : '#534AB7',
            fontSize        : '13px',
            fontWeight      : '600',
          }}>
            {student.name?.charAt(0).toUpperCase()}
          </div>
          <button
            onClick={handleLogout}
            style={{
              fontSize     : '12px',
              padding      : '5px 12px',
              borderRadius : '6px',
              border       : '0.5px solid #e5e5e0',
              background   : 'transparent',
              cursor       : 'pointer',
              color        : '#666',
            }}
          >
            Logout
          </button>
        </div>
      )}
    </nav>
  )
}