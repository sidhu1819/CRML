const express      = require('express')
const cors         = require('cors')
const dotenv       = require('dotenv')
const connectDB    = require('./config/db')
const errorHandler = require('./middleware/errorHandler')
const authRoutes   = require('./routes/auth')
const recommendRoutes = require('./routes/recommend')

dotenv.config()

// ── Connect to MongoDB ────────────────────────
connectDB()

const app  = express()
const PORT = process.env.PORT || 5000

// ── Middleware ────────────────────────────────
app.use(cors({
  origin      : process.env.CLIENT_URL || 'http://localhost:3000',
  credentials : true,
}))
app.use(express.json())

// ── Log every request in development ─────────
if (process.env.NODE_ENV !== 'production') {
  app.use((req, _res, next) => {
    console.log(`[${new Date().toISOString()}] ${req.method} ${req.url}`)
    next()
  })
}

// ── Routes ────────────────────────────────────
app.get('/', (_req, res) => res.json({
  message : 'Course Recommender API',
  version : '1.0.0',
  routes  : [
    'POST /api/auth/register',
    'POST /api/auth/login',
    'GET  /api/auth/me',
    'POST /api/recommend',
    'POST /api/recommend/guest',
    'POST /api/recommend/rate',
    'GET  /api/recommend/history',
    'GET  /api/recommend/ml-health',
  ]
}))

app.use('/api/auth',      authRoutes)
app.use('/api/recommend', recommendRoutes)

// ── 404 handler ───────────────────────────────
app.use((_req, res) => res.status(404).json({ error: 'Route not found' }))

// ── Global error handler ──────────────────────
app.use(errorHandler)

// ── Start ─────────────────────────────────────
app.listen(PORT, () => {
  console.log(`\nServer running on port ${PORT}`)
  console.log(`ML service expected at: ${process.env.ML_SERVICE_URL}`)
  console.log(`Client expected at:     ${process.env.CLIENT_URL}\n`)
})