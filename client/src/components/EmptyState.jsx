export default function EmptyState({ onRetry }) {
  return (
    <div style={{
      display        : 'flex',
      flexDirection  : 'column',
      alignItems     : 'center',
      justifyContent : 'center',
      padding        : '60px 24px',
      textAlign      : 'center',
      gap            : '16px',
    }}>
      <div style={{
        width        : '56px',
        height       : '56px',
        borderRadius : '12px',
        background   : '#EEEDFE',
        display      : 'flex',
        alignItems   : 'center',
        justifyContent: 'center',
        fontSize     : '24px',
      }}>
        ?
      </div>
      <div>
        <p style={{ fontWeight: '500', margin: '0 0 6px' }}>
          No recommendations yet
        </p>
        <p style={{ fontSize: '13px', color: '#888', margin: 0 }}>
          Rate a few courses to get personalised suggestions
        </p>
      </div>
      <button
        onClick={onRetry}
        style={{
          padding      : '8px 20px',
          borderRadius : '8px',
          border       : '0.5px solid #7F77DD',
          background   : '#EEEDFE',
          color        : '#534AB7',
          fontWeight   : '500',
          cursor       : 'pointer',
          fontSize     : '13px',
        }}
      >
        Try again
      </button>
    </div>
  )
}