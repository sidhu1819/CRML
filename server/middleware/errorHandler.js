const errorHandler = (err, req, res, next) => {
  console.error(`[ERROR] ${req.method} ${req.url} — ${err.message}`)

  const status = err.statusCode || 500

  res.status(status).json({
    error   : err.message || 'Internal server error',
    path    : req.url,
    method  : req.method,
  })
}

module.exports = errorHandler